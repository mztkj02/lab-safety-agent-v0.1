# -*- coding: utf-8 -*-
"""r906 账号管理页（管理员 GET /accounts）的自包含 HTML/CSS/JS。

不引用任何外部字体、脚本、样式或图片；CSP 只允许本页内联资源与同源 fetch。
用户表中的每一个字段都由 JS 用 textContent 写入，服务端只插入经过 HTML 转义的
当前管理员显示名。密码只在内存 / password 输入框中使用，不写 console、不落日志。
"""
from __future__ import annotations

import html as _html


def _escape(value) -> str:
    return _html.escape("" if value is None else str(value), quote=True)


_ACCOUNTS_HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<meta name="robots" content="noindex, nofollow, noarchive" />
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; img-src data:; base-uri 'none'; form-action 'self'" />
<title>LabScope · 账号管理</title>
<link rel="icon" href="data:," />
<style>
:root{--blue:#008574;--blue-soft:#e6f7f3;--deep:#036b60;--ink:#0b3b3c;--muted:#5a6b70;--line:#d6e2e0;--bg:#f4fbf9;--danger:#b42318;--danger-soft:#fef3f2;--ok:#0a6b45;--ok-soft:#e8f7ef;}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;min-height:100vh;color:var(--ink);background:radial-gradient(1100px 520px at 12% -5%,#dff7f1 0%,transparent 60%),radial-gradient(900px 480px at 100% 0%,#e8f4ef 0%,transparent 60%),var(--bg);
 font-family:"Microsoft YaHei","PingFang SC","Noto Sans CJK SC",system-ui,-apple-system,"Segoe UI",sans-serif}
a{color:var(--deep);text-decoration:none}
a:hover{text-decoration:underline}
.wrap{width:min(1240px,100%);margin:0 auto;padding:0 20px}
.topbar{background:rgba(255,255,255,.88);border-bottom:1px solid var(--line);position:sticky;top:0;z-index:10}
.topbar .bar{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:12px 0;flex-wrap:wrap}
.brand{display:flex;align-items:center;gap:10px;color:var(--ink)}
.brand:hover{text-decoration:none}
.logo{width:38px;height:38px;flex:0 0 38px;border-radius:10px;background:var(--blue);display:flex;align-items:center;justify-content:center}
.logo svg{width:24px;height:24px;display:block}
.brand-text{font-weight:800;font-size:18px;line-height:1.1}
.brand-text small{display:block;font-size:11px;color:var(--muted);font-weight:500;margin-top:2px}
.who{display:flex;align-items:center;gap:10px;flex-wrap:wrap;font-size:13px;color:var(--muted)}
.who-name{font-weight:700;color:var(--ink)}
.back{display:inline-block;border:1px solid var(--line);background:#fff;border-radius:9px;padding:7px 12px;font-weight:600;font-size:13px;color:var(--deep)}
.back:hover{background:var(--blue-soft);text-decoration:none}
main{padding-top:26px;padding-bottom:26px}
.hero h1{font-size:26px;margin:0 0 8px;letter-spacing:.3px}
.hero p{margin:0;font-size:14px;line-height:1.75;color:var(--muted);max-width:860px}
.notice{margin-top:14px;padding:10px 14px;border-radius:11px;border:1px solid #f0dca6;background:#fffaf0;color:#755100;font-size:12.5px;line-height:1.7}
.flash{margin-top:16px;padding:11px 14px;border-radius:11px;border:1px solid var(--line);background:#fff;font-size:13.5px;line-height:1.6;overflow-wrap:anywhere}
.flash-ok{border-color:#bfe4d2;background:var(--ok-soft);color:var(--ok)}
.flash-err{border-color:#f3c3bd;background:var(--danger-soft);color:var(--danger)}
.card{margin-top:18px;background:#fff;border:1px solid var(--line);border-radius:18px;box-shadow:0 18px 44px rgba(4,60,55,.07);padding:20px 22px}
.card h2{font-size:17px;margin:0}
.card-head{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
.sub{font-size:12.5px;color:var(--muted);line-height:1.65;margin:6px 0 0}
form.create{margin-top:16px;display:grid;grid-template-columns:1.05fr 1.05fr .75fr 1.25fr auto;gap:12px;align-items:end}
.field{display:flex;flex-direction:column;min-width:0}
.field label{font-size:12.5px;color:var(--muted);margin-bottom:5px;font-weight:600}
.field .help{font-size:11.5px;color:var(--muted);margin-top:4px;line-height:1.5}
input[type=text],input[type=password],select{width:100%;min-height:44px;font:16px/1.35 "Microsoft YaHei","PingFang SC",system-ui,sans-serif;border:1.5px solid var(--line);border-radius:10px;padding:10px 11px;color:var(--ink);background:#fff;outline:none}
input:focus,select:focus{border-color:var(--blue);box-shadow:0 0 0 3px rgba(0,133,116,.16)}
button{font:inherit}
.btn{border:1px solid var(--line);border-radius:9px;background:#fff;color:var(--deep);font-size:13px;font-weight:600;padding:8px 13px;cursor:pointer;white-space:nowrap;min-height:36px}
.btn:hover{background:var(--blue-soft)}
.btn:disabled{opacity:.6;cursor:default}
.btn-primary{background:var(--blue);border-color:var(--blue);color:#fff;padding:10px 20px;min-height:44px;font-size:14px}
.btn-primary:hover{background:var(--deep)}
.btn-danger{color:var(--danger);border-color:#f3c3bd}
.btn-danger:hover{background:var(--danger-soft)}
.form-actions{display:flex;align-items:end}
.form-actions .btn{width:100%}
.table-wrap{overflow-x:auto;margin-top:14px;border:1px solid var(--line);border-radius:13px}
table{width:100%;border-collapse:collapse;font-size:13px;min-width:1060px}
thead th{text-align:left;font-size:12px;font-weight:700;color:var(--muted);background:#f7fbfa;padding:10px 12px;border-bottom:1px solid var(--line);white-space:nowrap}
tbody td{padding:11px 12px;border-bottom:1px solid #edf3f1;vertical-align:middle;overflow-wrap:anywhere}
tbody tr:last-child td{border-bottom:0}
.uname{font-weight:700;font-size:13.5px}
.display-name{font-weight:600}
.badge{display:inline-block;border-radius:999px;padding:2px 9px;font-size:12px;font-weight:700;line-height:1.7;background:#eef4f3;color:#40545a}
.badge-owner{background:#fdf0d5;color:#8a5a00;border:1px solid #f0dca6}
.badge-admin{background:#e7f1ff;color:#1d4e9e}
.badge-member{background:#eef4f3;color:#40545a}
.badge-on{background:#e8f7ef;color:#0a6b45}
.badge-off{background:#fef3f2;color:#b42318}
.muted{color:var(--muted)}
.ops{display:flex;align-items:flex-start;gap:7px;flex-wrap:wrap}
.role-select{width:auto;min-width:120px;min-height:34px;padding:6px 8px;font-size:13px}
details.reset{position:relative}
details.reset>summary{list-style:none;cursor:pointer;user-select:none;display:inline-block;border:1px solid var(--line);border-radius:9px;background:#fff;color:var(--deep);font-size:13px;font-weight:600;padding:8px 12px;white-space:nowrap;min-height:36px;line-height:1.25}
details.reset>summary::-webkit-details-marker{display:none}
details.reset>summary::after{content:" ▾";font-size:11px;color:var(--muted)}
details.reset[open]>summary{background:var(--blue-soft)}
.reset-form{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px;align-items:center}
.reset-form input{width:190px;min-height:36px;padding:7px 9px;font-size:13px}
.reset-form .btn{min-height:36px}
.loading{font-size:13px;color:var(--muted);padding:14px 2px 4px}
.empty{font-size:13px;color:var(--muted);padding:14px 2px 4px}
footer{font-size:12px;color:#8a9aa0;text-align:center;padding:22px 16px 12px}
@media (max-width:1040px){
 form.create{grid-template-columns:1fr 1fr}
 .form-actions{grid-column:1 / -1}
 .form-actions .btn{width:auto}
}
@media (max-width:820px){
 .wrap{padding:0 14px}
 main{padding-top:18px}
 .hero h1{font-size:22px}
 .card{padding:16px 14px;border-radius:15px}
 form.create{grid-template-columns:1fr}
 .table-wrap{border:0;border-radius:0;overflow:visible;margin-top:10px}
 table{min-width:0;display:block}
 thead{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
 tbody{display:block}
 tbody tr{display:block;border:1px solid var(--line);border-radius:13px;padding:8px 12px 10px;margin:0 0 12px;background:#fff}
 tbody tr:last-child{margin-bottom:0}
 tbody td{display:flex;align-items:center;justify-content:space-between;gap:14px;border:0;padding:7px 0;text-align:right}
 tbody td::before{content:attr(data-label);flex:0 0 auto;font-size:12px;font-weight:700;color:var(--muted);text-align:left;white-space:nowrap}
 tbody td[data-label="操作"]{display:block;text-align:left;border-top:1px dashed var(--line);margin-top:6px;padding-top:10px}
 tbody td[data-label="操作"]::before{display:block;margin-bottom:8px}
 .ops{align-items:center}
 .reset-form{width:100%}
 .reset-form input{flex:1;width:auto;min-width:150px}
 .reset-form .btn{flex:0 0 auto}
}
</style>
</head>
<body>
<header class="topbar">
  <div class="wrap bar">
    <a class="brand" href="/" aria-label="LabScope 首页">
      <span class="logo" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none"><path d="M9 3h6M10 3v5.2L5.6 17a3 3 0 0 0 2.7 4.2h7.4a3 3 0 0 0 2.7-4.2L14 8.2V3" stroke="#fff" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/><path d="M7.4 14.4h9.2l1.4 3.1a1.3 1.3 0 0 1-1.2 1.8H7.2A1.3 1.3 0 0 1 6 17.5l1.4-3.1Z" fill="#8ce3d3"/></svg></span>
      <span class="brand-text">LabScope<small>实验室安全分析系统 · 账号管理</small></span>
    </a>
    <div class="who">
      <span>当前账号：<span id="admin-name" class="who-name">__ADMIN_NAME__</span> <span id="viewer-role" class="badge badge-__VIEWER_ROLE__">__VIEWER_ROLE_LABEL__</span></span>
      <a class="back" href="/members">成员名单</a>
      <a class="back" href="/">返回 LabScope</a>
    </div>
  </div>
</header>
<main class="wrap">
  <section class="hero">
    <h1>账号管理</h1>
    <p>OP（群主）可管理除自己外的管理员与普通成员、提升或撤销管理员、停用/启用账号、重置密码、修改显示名和强制下线；管理员只能管理普通成员账号。停用账号、修改角色或重置密码后，该账号的现有登录会话会立即失效；强制下线只撤销当前全部会话，该账号之后仍可重新登录。</p>
    <div class="notice" role="note"><b>账号操作会写入操作日志；密码只以哈希（PBKDF2）形式存储。</b> 请勿把密码发到日志、聊天工具或其它地方；本页不会再次显示密码。</div>
  </section>
  <div id="flash" class="flash" role="status" aria-live="polite" hidden></div>

  <section class="card" aria-labelledby="create-title">
    <h2 id="create-title">新增成员</h2>
    <p class="sub">填写后立即创建账号。用户名不区分大小写，显示名留空时使用用户名。</p>
    <form class="create" id="create-form" method="post" action="/accounts" autocomplete="off" novalidate>
      <div class="field">
        <label for="new-username">用户名</label>
        <input id="new-username" name="username" type="text" autocomplete="off" autocapitalize="off" spellcheck="false" maxlength="64" placeholder="2–64 个字符" required />
      </div>
      <div class="field">
        <label for="new-display-name">显示名</label>
        <input id="new-display-name" name="display_name" type="text" maxlength="50" placeholder="可留空，最长 50 字" />
      </div>
__CREATE_ROLE_FIELD__
      <div class="field">
        <label for="new-password">临时密码</label>
        <input id="new-password" name="password" type="password" autocomplete="new-password" minlength="12" maxlength="1024" placeholder="至少 12 个字符" required />
        <div class="help">至少 12 个字符；创建成功后输入框会清空。</div>
      </div>
      <div class="form-actions">
        <button type="submit" class="btn btn-primary" id="create-submit">创建账号</button>
      </div>
    </form>
    <div id="create-msg" class="flash" role="alert" aria-live="assertive" hidden></div>
  </section>

  <section class="card" aria-labelledby="list-title">
    <div class="card-head">
      <div>
        <h2 id="list-title">用户列表</h2>
        <p class="sub">OP（群主）可管理除自己外的管理员和成员（含提升/撤销管理员）；管理员只显示其可管理的普通成员，不能改角色。不能停用或降权自己，系统始终保留至少一名启用的 OP（群主）。</p>
      </div>
      <button type="button" class="btn" id="reload">刷新</button>
    </div>
    <div id="loading" class="loading" role="status" hidden>正在加载账号…</div>
    <div id="empty" class="empty" hidden>暂无账号。</div>
    <div class="table-wrap" id="table-wrap" hidden>
      <table>
        <thead>
          <tr>
            <th scope="col">用户名</th>
            <th scope="col">显示名</th>
            <th scope="col">角色</th>
            <th scope="col">状态</th>
            <th scope="col">创建时间</th>
            <th scope="col">更新时间</th>
            <th scope="col">操作</th>
          </tr>
        </thead>
        <tbody id="user-rows"></tbody>
      </table>
    </div>
  </section>

  <noscript><div class="notice" style="margin-top:18px">此页面需要启用 JavaScript 才能加载账号列表和执行操作。请启用后刷新页面。</div></noscript>
  <footer>LabScope · 多账号访问 · 账号管理</footer>
</main>
<script>
(function () {
  'use strict';

  var csrfToken = '';
  var users = [];
  var flashEl = document.getElementById('flash');
    var formEl = document.getElementById('create-form');
    var createBtn = document.getElementById('create-submit');
    var createMsg = document.getElementById('create-msg');
  var tbody = document.getElementById('user-rows');
  var tableWrap = document.getElementById('table-wrap');
  var emptyEl = document.getElementById('empty');
  var loadingEl = document.getElementById('loading');
  var reloadBtn = document.getElementById('reload');
  var viewer = { id: null, role: '' };
  var ROLE_LABELS = { owner: 'OP（群主）', admin: '管理员', member: '成员' };

  function roleLabel(role) {
    return ROLE_LABELS[role] || role || '成员';
  }

  function roleClass(role) {
    return role === 'owner' ? 'badge-owner' : (role === 'admin' ? 'badge-admin' : 'badge-member');
  }

  function sameId(a, b) {
    return a !== null && a !== undefined && b !== null && b !== undefined && String(a) === String(b);
  }

  function canManage(user) {
    if (viewer.role === 'owner') return !sameId(user.id, viewer.id) && user.role !== 'owner';
    if (viewer.role === 'admin') return user.role === 'member';
    return false;
  }

  function canRename(user) {
    return canManage(user) || (viewer.role === 'owner' && sameId(user.id, viewer.id));
  }

    function showFlash(text, kind) {
    var msg = (text === null || text === undefined) ? '' : String(text);
    flashEl.textContent = msg;
    flashEl.className = 'flash' + (kind === 'error' ? ' flash-err' : (kind === 'ok' ? ' flash-ok' : ''));
      flashEl.hidden = !msg;
    }

    // 手机端点「创建账号」时，顶部 #flash 在屏幕外；创建的结果/校验原因必须出现在按钮下方。
    function showCreateMsg(text, kind) {
      var msg = (text === null || text === undefined) ? '' : String(text);
      createMsg.textContent = msg;
      createMsg.className = 'flash' + (kind === 'error' ? ' flash-err' : (kind === 'ok' ? ' flash-ok' : ''));
      createMsg.hidden = !msg;
      if (msg) {
        try { createMsg.scrollIntoView({ block: 'center', behavior: 'smooth' }); }
        catch (e) { createMsg.scrollIntoView(); }
      }
    }

  function goLogin() {
    window.location.replace('/login?next=' + encodeURIComponent('/accounts'));
  }

  function cookieValue(name) {
    var all = document.cookie ? document.cookie.split('; ') : [];
    for (var i = 0; i < all.length; i++) {
      var pos = all[i].indexOf('=');
      if (pos > 0 && all[i].slice(0, pos) === name) {
        try { return decodeURIComponent(all[i].slice(pos + 1)); }
        catch (err) { return all[i].slice(pos + 1); }
      }
    }
    return '';
  }

  function apiError(message, status, code) {
    var err = new Error(message);
    err.name = 'ApiError';
    err.status = status;
    err.code = code || '';
    err.redirected = false;
    return err;
  }

  async function api(method, path, body) {
    var upper = String(method || 'GET').toUpperCase();
    var headers = { 'Accept': 'application/json' };
    if (upper !== 'GET') {
      headers['X-CSRF-Token'] = csrfToken || cookieValue('labscope_csrf') || '';
    }
    if (body !== undefined) headers['Content-Type'] = 'application/json';
    var response;
    try {
      response = await fetch(path, {
        method: upper,
        headers: headers,
        credentials: 'same-origin',
        cache: 'no-store',
        body: body === undefined ? undefined : JSON.stringify(body)
      });
    } catch (netErr) {
      throw apiError('网络连接失败，请检查网络后重试。', 0, 'network_error');
    }
    var data = null;
    try { data = await response.json(); } catch (parseErr) { data = null; }
    if (response.status === 401) {
      goLogin();
      var e401 = apiError('登录已失效，正在前往登录页…', 401, 'account_auth_required');
      e401.redirected = true;
      throw e401;
    }
    if (!response.ok || !data || data.ok === false) {
      var message = (data && typeof data.error === 'string' && data.error)
        ? data.error : ('操作失败（HTTP ' + response.status + '）');
      throw apiError(message, response.status, data && data.error_code);
    }
    return data;
  }

  async function loadSession() {
    var status = await api('GET', '/api/auth/status');
    if (!status || status.authenticated !== true) {
      goLogin();
      var err = apiError('请先登录。', 401, 'account_auth_required');
      err.redirected = true;
      throw err;
    }
    csrfToken = typeof status.csrf_token === 'string' ? status.csrf_token : '';
    if (status.user && typeof status.user.display_name === 'string' && status.user.display_name) {
      var nameEl = document.getElementById('admin-name');
      if (nameEl) nameEl.textContent = status.user.display_name;
    }
    if (status.user) {
      viewer.id = status.user.id;
      viewer.role = typeof status.user.role === 'string' ? status.user.role : '';
    }
    if (viewer.role !== 'owner' && viewer.role !== 'admin') {
      throw apiError('需要管理员或 OP（群主）权限。', 403, 'account_admin_required');
    }
    var viewerRoleEl = document.getElementById('viewer-role');
    if (viewerRoleEl) viewerRoleEl.textContent = roleLabel(viewer.role);
  }

  function toUsers(payload) {
    var list = [];
    if (Array.isArray(payload)) list = payload;
    else if (payload && Array.isArray(payload.accounts)) list = payload.accounts;
    else if (payload && Array.isArray(payload.users)) list = payload.users;
    return list.map(function (raw) {
      var item = (raw && typeof raw === 'object') ? raw : {};
      var id = (item.id !== undefined && item.id !== null) ? item.id : item.user_id;
      var uname = (item.username === null || item.username === undefined) ? '' : String(item.username);
      var display = item.display_name;
      if (display === null || display === undefined) display = item.displayName;
      if (display === null || display === undefined) display = uname;
      var enabledRaw = item.enabled;
      var enabled = enabledRaw === true || enabledRaw === 1 || enabledRaw === '1' || enabledRaw === 'true';
      var created = item.created_at;
      if (created === undefined) created = item.created;
      if (created === undefined) created = item.createdAt;
      var updated = item.updated_at;
      if (updated === undefined) updated = item.updated;
      if (updated === undefined) updated = item.updatedAt;
      var role = (item.role === null || item.role === undefined) ? 'member' : String(item.role);
      return {
        id: id,
        username: uname,
        display_name: String(display),
        role: role,
        enabled: enabled,
        created_at: created,
        updated_at: updated
      };
    });
  }

  function formatTime(value) {
    if (value === null || value === undefined || value === '') return '—';
    var date;
    if (typeof value === 'number' || (typeof value === 'string' && /^\d+(\.\d+)?$/.test(value))) {
      var n = Number(value);
      if (!isFinite(n)) return '—';
      date = new Date(n < 1000000000000 ? n * 1000 : n);
    } else {
      date = new Date(value);
    }
    if (isNaN(date.getTime())) return String(value);
    function pad(v) { return v < 10 ? '0' + v : String(v); }
    return date.getFullYear() + '-' + pad(date.getMonth() + 1) + '-' + pad(date.getDate())
      + ' ' + pad(date.getHours()) + ':' + pad(date.getMinutes());
  }

  function addCell(row, label, text, className) {
    var td = document.createElement('td');
    td.setAttribute('data-label', label);
    var span = document.createElement('span');
    if (className) span.className = className;
    span.textContent = text;
    td.appendChild(span);
    row.appendChild(td);
    return td;
  }

  function endpointFor(user) {
    return '/api/accounts/' + encodeURIComponent(String(user.id));
  }

  function buildRow(user) {
    var tr = document.createElement('tr');
    addCell(tr, '用户名', user.username || '—', 'uname');
    addCell(tr, '显示名', user.display_name || '—', 'display-name');
    addCell(tr, '角色', roleLabel(user.role), 'badge ' + roleClass(user.role));
    addCell(tr, '状态', user.enabled ? '已启用' : '已停用',
      'badge ' + (user.enabled ? 'badge-on' : 'badge-off'));
    addCell(tr, '创建时间', formatTime(user.created_at), 'muted');
    addCell(tr, '更新时间', formatTime(user.updated_at), 'muted');

    var opsTd = document.createElement('td');
    opsTd.setAttribute('data-label', '操作');
    var ops = document.createElement('div');
    ops.className = 'ops';
    var manageable = canManage(user);

    if (manageable) {
      var toggle = document.createElement('button');
      toggle.type = 'button';
      toggle.className = 'btn';
      toggle.textContent = user.enabled ? '停用' : '启用';
      toggle.setAttribute('aria-label', (user.enabled ? '停用账号 ' : '启用账号 ') + user.username);
      toggle.addEventListener('click', async function () {
        var nextEnabled = !user.enabled;
        toggle.disabled = true;
        try {
          await api('PATCH', endpointFor(user), { enabled: nextEnabled });
          showFlash((nextEnabled ? '已启用账号 ' : '已停用账号 ') + user.username + '。', 'ok');
          await loadAccounts();
        } catch (err) {
          if (!err.redirected) showFlash(err.message || '操作失败，请重试。', 'error');
          toggle.disabled = false;
        }
      });
      ops.appendChild(toggle);
    }

__OWNER_ROLE_JS__

    if (canRename(user)) {
      var renameDetails = document.createElement('details');
      renameDetails.className = 'reset';
      var renameSummary = document.createElement('summary');
      renameSummary.textContent = '改显示名';
      renameDetails.appendChild(renameSummary);
      var renameForm = document.createElement('form');
      renameForm.className = 'reset-form';
      renameForm.method = 'post';
      renameForm.action = '/accounts';
      var renameInput = document.createElement('input');
      renameInput.type = 'text';
      renameInput.name = 'display_name';
      renameInput.maxLength = 50;
      renameInput.required = true;
      renameInput.autocomplete = 'off';
      renameInput.value = user.display_name || '';
      renameInput.setAttribute('aria-label', '为 ' + user.username + ' 设置显示名');
      var renameBtn = document.createElement('button');
      renameBtn.type = 'submit';
      renameBtn.className = 'btn';
      renameBtn.textContent = '保存显示名';
      renameForm.appendChild(renameInput);
      renameForm.appendChild(renameBtn);
      renameForm.addEventListener('submit', async function (ev) {
        ev.preventDefault();
        var nextName = String(renameInput.value || '').trim();
        if (nextName.length < 1 || nextName.length > 50) {
          showFlash('显示名需为 1–50 个字符。', 'error');
          renameInput.focus();
          return;
        }
        renameInput.disabled = true;
        renameBtn.disabled = true;
        try {
          await api('PATCH', endpointFor(user), { display_name: nextName });
          renameInput.value = nextName;
          renameDetails.open = false;
          showFlash('已修改 ' + user.username + ' 的显示名。', 'ok');
          if (sameId(user.id, viewer.id)) {
            var nameEl = document.getElementById('admin-name');
            if (nameEl) nameEl.textContent = nextName;
          }
          await loadAccounts();
        } catch (err) {
          if (!err.redirected) showFlash(err.message || '修改显示名失败，请重试。', 'error');
          renameInput.disabled = false;
          renameBtn.disabled = false;
        }
      });
      renameDetails.appendChild(renameForm);
      ops.appendChild(renameDetails);
    }

    if (manageable) {
      var details = document.createElement('details');
      details.className = 'reset';
      var summary = document.createElement('summary');
      summary.textContent = '重置密码';
      details.appendChild(summary);
      var resetForm = document.createElement('form');
      resetForm.className = 'reset-form';
      resetForm.method = 'post';
      resetForm.action = '/accounts';
      var resetInput = document.createElement('input');
      resetInput.type = 'password';
      resetInput.name = 'password';
      resetInput.minLength = 12;
      resetInput.maxLength = 1024;
      resetInput.autocomplete = 'new-password';
      resetInput.required = true;
      resetInput.placeholder = '新密码（至少 12 个字符）';
      resetInput.setAttribute('aria-label', '为 ' + user.username + ' 设置新密码');
      var resetBtn = document.createElement('button');
      resetBtn.type = 'submit';
      resetBtn.className = 'btn btn-danger';
      resetBtn.textContent = '确认重置';
      resetForm.appendChild(resetInput);
      resetForm.appendChild(resetBtn);
      resetForm.addEventListener('submit', async function (ev) {
        ev.preventDefault();
        var password = resetInput.value || '';
        if (password.length < 12) {
          showFlash('新密码至少需要 12 个字符。', 'error');
          resetInput.focus();
          return;
        }
        resetInput.disabled = true;
        resetBtn.disabled = true;
        try {
          await api('POST', endpointFor(user) + '/reset_password', { password: password, must_change_password: true });
          resetInput.value = '';
          details.open = false;
          showFlash('已重置 ' + user.username + ' 的密码；原有会话已失效，对方下次登录须先改密。', 'ok');
          await loadAccounts();
        } catch (err) {
          if (!err.redirected) showFlash(err.message || '重置密码失败，请重试。', 'error');
          resetInput.value = '';
          resetInput.disabled = false;
          resetBtn.disabled = false;
        }
      });
      details.appendChild(resetForm);
      ops.appendChild(details);
    }

    if (manageable) {
      var forceBtn = document.createElement('button');
      forceBtn.type = 'button';
      forceBtn.className = 'btn btn-danger';
      forceBtn.textContent = '强制下线';
      forceBtn.setAttribute('aria-label', '强制下线账号 ' + user.username + ' 的全部会话');
      forceBtn.addEventListener('click', async function () {
        if (!window.confirm('确定强制下线账号 ' + user.username + ' 的全部登录会话吗？该账号之后仍可重新登录。')) return;
        forceBtn.disabled = true;
        try {
          var result = await api('POST', endpointFor(user) + '/force_logout');
          var count = (result && result.session_count !== undefined && result.session_count !== null)
            ? String(result.session_count) : '0';
          showFlash('已强制下线账号 ' + user.username + '（' + count + ' 个会话）。', 'ok');
          await loadAccounts();
        } catch (err) {
          if (!err.redirected) showFlash(err.message || '强制下线失败，请重试。', 'error');
          forceBtn.disabled = false;
        }
      });
      ops.appendChild(forceBtn);
    }

    if (!ops.firstChild) {
      var dash = document.createElement('span');
      dash.className = 'muted';
      dash.textContent = '—';
      ops.appendChild(dash);
    }
    opsTd.appendChild(ops);
    tr.appendChild(opsTd);
    return tr;
  }

  async function loadAccounts() {
    reloadBtn.disabled = true;
    loadingEl.hidden = false;
    loadingEl.textContent = '正在加载账号…';
    try {
      var data = await api('GET', '/api/accounts');
      users = toUsers(data);
      while (tbody.firstChild) tbody.removeChild(tbody.firstChild);
      for (var i = 0; i < users.length; i++) tbody.appendChild(buildRow(users[i]));
      tableWrap.hidden = users.length === 0;
      emptyEl.hidden = users.length !== 0;
      loadingEl.hidden = true;
    } catch (err) {
      loadingEl.textContent = '加载失败，请点击“刷新”重试。';
      if (!err.redirected) showFlash(err.message || '加载账号失败。', 'error');
    } finally {
      reloadBtn.disabled = false;
    }
  }

  formEl.addEventListener('submit', async function (ev) {
    ev.preventDefault();
    var username = String(formEl.elements.username.value || '').trim();
    var displayName = String(formEl.elements.display_name.value || '').trim();
__CREATE_ROLE_JS__
    var password = String(formEl.elements.password.value || '');
    if (username.length < 2 || username.length > 64) {
      formEl.elements.username.focus();
      showCreateMsg('用户名长度需为 2–64 个字符（你输入了 ' + username.length + ' 个字符）。', 'error');
      return;
    }
    if (displayName.length > 50) {
      formEl.elements.display_name.focus();
      showCreateMsg('显示名最长 50 个字符（你输入了 ' + displayName.length + ' 个字符）。', 'error');
      return;
    }
    if (password.length < 12) {
      formEl.elements.password.focus();
      showCreateMsg('临时密码至少需要 12 个字符（你输入了 ' + password.length + ' 个字符），现在还不能创建。', 'error');
      return;
    }
    var payload = { username: username, password: password, must_change_password: true };
__CREATE_ROLE_PAYLOAD__
    if (displayName) payload.display_name = displayName;
    createBtn.disabled = true;
    createBtn.textContent = '正在创建…';
    showFlash('', '');
    showCreateMsg('', '');
    try {
      await api('POST', '/api/accounts', payload);
      formEl.reset();
      formEl.elements.password.value = '';
__CREATE_ROLE_RESET__
      showCreateMsg('已创建账号 ' + username + '。请转交临时密码；对方首次登录须先改密，页面不会再次显示。', 'ok');
      if (window.matchMedia && !window.matchMedia('(pointer: coarse)').matches) formEl.elements.username.focus();
      await loadAccounts();
    } catch (err) {
      if (!err.redirected) showCreateMsg(err.message || '创建账号失败，请重试。', 'error');
    } finally {
      createBtn.disabled = false;
      createBtn.textContent = '创建账号';
    }
  });

  reloadBtn.addEventListener('click', function () {
    showFlash('', '');
    loadAccounts();
  });

  (async function () {
    try {
      await loadSession();
    } catch (err) {
      loadingEl.hidden = true;
      if (!err.redirected) showFlash(err.message || '无法读取登录状态，请刷新页面重试。', 'error');
      return;
    }
    await loadAccounts();
  })();
})();
</script>
</body>
</html>
"""


_FORBIDDEN_HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<meta name="robots" content="noindex, nofollow, noarchive" />
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'self'" />
<title>需要管理员权限 · LabScope</title>
<link rel="icon" href="data:," />
<style>
:root{--blue:#008574;--blue-soft:#e6f7f3;--deep:#036b60;--ink:#0b3b3c;--muted:#5a6b70;--line:#d6e2e0;}
*{box-sizing:border-box}
body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;padding:24px 16px;
 font-family:"Microsoft YaHei","PingFang SC","Noto Sans CJK SC",system-ui,-apple-system,"Segoe UI",sans-serif;
 background:radial-gradient(1200px 600px at 15% 8%,#dff7f1 0%,transparent 60%),radial-gradient(900px 500px at 95% 100%,#e8f4ef 0%,transparent 65%),#f4fbf9;color:var(--ink)}
.card{width:min(480px,100%);background:#fff;border:1px solid var(--line);border-radius:20px;box-shadow:0 24px 60px rgba(4,60,55,.12);padding:28px 26px}
.top{display:flex;align-items:center;gap:12px;margin-bottom:16px}
.logo{width:44px;height:44px;flex:0 0 44px;border-radius:12px;background:var(--blue);display:flex;align-items:center;justify-content:center}
.logo svg{width:27px;height:27px;display:block}
.brand{font-size:20px;font-weight:800;line-height:1.15}
.brand small{display:block;font-size:11.5px;font-weight:500;color:var(--muted);margin-top:3px}
h1{font-size:21px;margin:0 0 10px}
p{font-size:13.5px;line-height:1.8;color:var(--muted);margin:0 0 12px}
.who{color:var(--ink);font-weight:700;overflow-wrap:anywhere}
.back{display:inline-block;margin-top:8px;border:0;border-radius:10px;background:var(--blue);color:#fff;font-size:14px;font-weight:700;padding:11px 18px;text-decoration:none}
.back:hover{background:var(--deep)}
</style>
</head>
<body>
<main class="card">
  <div class="top">
    <div class="logo" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none"><path d="M9 3h6M10 3v5.2L5.6 17a3 3 0 0 0 2.7 4.2h7.4a3 3 0 0 0 2.7-4.2L14 8.2V3" stroke="#fff" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/><path d="M7.4 14.4h9.2l1.4 3.1a1.3 1.3 0 0 1-1.2 1.8H7.2A1.3 1.3 0 0 1 6 17.5l1.4-3.1Z" fill="#8ce3d3"/></svg></div>
    <div class="brand">LabScope<small>实验室安全分析系统</small></div>
  </div>
  <h1>需要管理员权限</h1>
  <p>当前登录账号 <span class="who">__ADMIN_NAME__</span> 没有账号管理权限（需要管理员或 OP（群主）），无法查看「账号管理」页面或执行账号操作。</p>
  <p>你可以查看<a href="/members" style="color:var(--deep);font-weight:700">实验室成员名单</a>（只读）。如需管理权限，请联系 OP（群主）。</p>
  <a class="back" href="/members">查看实验室成员名单</a>
  <a class="back" href="/">返回 LabScope</a>
</main>
</body>
</html>
"""


_CREATE_ROLE_FIELD = r"""      <div class="field">
        <label for="new-role">角色</label>
        <select id="new-role" name="role">
          <option value="member" selected>成员 member</option>
          <option value="admin">管理员 admin</option>
        </select>
        <div class="help">只有 OP（群主）可以创建管理员账号。</div>
      </div>"""

_CREATE_ROLE_JS = r"""    var role = formEl.elements.role.value === 'admin' ? 'admin' : 'member';"""
_CREATE_ROLE_PAYLOAD = r"""    payload.role = role;"""
_CREATE_ROLE_RESET = r"""      formEl.elements.role.value = 'member';"""

# 仅注入 owner 版页面：每行的“提升/撤销管理员”下拉（只提供 member/admin，绝不提供 owner）。
_OWNER_ROLE_JS = r"""    if (manageable && user.role !== 'owner') {
      var roleSelect = document.createElement('select');
      roleSelect.className = 'role-select';
      roleSelect.setAttribute('aria-label', '修改 ' + user.username + ' 的角色');
      var memberOpt = document.createElement('option');
      memberOpt.value = 'member';
      memberOpt.textContent = '成员 member';
      var adminOpt = document.createElement('option');
      adminOpt.value = 'admin';
      adminOpt.textContent = '管理员 admin';
      roleSelect.appendChild(memberOpt);
      roleSelect.appendChild(adminOpt);
      roleSelect.value = user.role === 'admin' ? 'admin' : 'member';
      roleSelect.addEventListener('change', async function () {
        var nextRole = roleSelect.value === 'admin' ? 'admin' : 'member';
        var previousRole = user.role === 'admin' ? 'admin' : 'member';
        if (nextRole === previousRole) return;
        roleSelect.disabled = true;
        try {
          await api('PATCH', endpointFor(user), { role: nextRole });
          showFlash('已将 ' + user.username + ' 的角色改为' + roleLabel(nextRole) + '。', 'ok');
          await loadAccounts();
        } catch (err) {
          if (!err.redirected) showFlash(err.message || '修改角色失败，请重试。', 'error');
          roleSelect.value = previousRole;
          roleSelect.disabled = false;
        }
      });
      ops.appendChild(roleSelect);
    }"""

_ROLE_LABELS = {"owner": "OP（群主）", "admin": "管理员", "member": "成员"}


def render_accounts_page(user) -> str:
    """渲染账号管理页。user 为 g.user，仅 owner/admin 可到达（服务端已确认）。

    owner 版包含角色下拉/创建角色选择与全部账号；admin 版完全不注入“改角色”的
    HTML/JS，只提供可管理普通成员所需控件（服务端仍对所有写操作兜底鉴权）。
    """
    user = user or {}
    role = str(user.get("role") or "")
    if role not in ("owner", "admin"):
        return render_accounts_forbidden_page(user)
    is_owner = role == "owner"
    display = user.get("display_name") or user.get("username") or "管理员"
    html = _ACCOUNTS_HTML
    html = html.replace("__ADMIN_NAME__", _escape(display))
    html = html.replace("__VIEWER_ROLE_LABEL__", _escape(_ROLE_LABELS.get(role, role)))
    html = html.replace("__VIEWER_ROLE__", _escape(role))
    html = html.replace("__CREATE_ROLE_FIELD__", _CREATE_ROLE_FIELD if is_owner else "")
    html = html.replace("__CREATE_ROLE_JS__", _CREATE_ROLE_JS if is_owner else "")
    html = html.replace("__CREATE_ROLE_PAYLOAD__", _CREATE_ROLE_PAYLOAD if is_owner else "")
    html = html.replace("__CREATE_ROLE_RESET__", _CREATE_ROLE_RESET if is_owner else "")
    html = html.replace("__OWNER_ROLE_JS__", _OWNER_ROLE_JS if is_owner else "")
    return html


def render_accounts_forbidden_page(user) -> str:
    """渲染 403 友好提示页；非管理员访问 /accounts 时使用。"""
    user = user or {}
    display = user.get("display_name") or user.get("username") or "当前账号"
    return _FORBIDDEN_HTML.replace("__ADMIN_NAME__", _escape(display))


# ---------------------------------------------------------------------------
# /members：任意已登录账号可读的「实验室成员名单」（服务端渲染，自包含）
# ---------------------------------------------------------------------------
_MEMBERS_HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<meta name="robots" content="noindex, nofollow, noarchive" />
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'self'" />
<title>实验室成员名单 · LabScope</title>
<link rel="icon" href="data:," />
<style>
:root{--blue:#008574;--blue-soft:#e6f7f3;--deep:#036b60;--ink:#0b3b3c;--muted:#5a6b70;--line:#d6e2e0;--bg:#f4fbf9;--ok:#0a6b45;--ok-soft:#e8f7ef;--off:#b42318;--off-soft:#fef3f2;}
*{box-sizing:border-box}
body{margin:0;min-height:100vh;color:var(--ink);background:radial-gradient(1100px 520px at 12% -5%,#dff7f1 0%,transparent 60%),radial-gradient(900px 480px at 100% 0%,#e8f4ef 0%,transparent 60%),var(--bg);
 font-family:"Microsoft YaHei","PingFang SC","Noto Sans CJK SC",system-ui,-apple-system,"Segoe UI",sans-serif}
a{color:var(--deep);text-decoration:none}
a:hover{text-decoration:underline}
.wrap{width:min(1120px,100%);margin:0 auto;padding:0 20px}
.topbar{background:rgba(255,255,255,.88);border-bottom:1px solid var(--line);position:sticky;top:0;z-index:10}
.bar{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:12px 0;flex-wrap:wrap}
.brand{display:flex;align-items:center;gap:10px;color:var(--ink)}
.brand:hover{text-decoration:none}
.logo{width:38px;height:38px;flex:0 0 38px;border-radius:10px;background:var(--blue);display:flex;align-items:center;justify-content:center}
.logo svg{width:24px;height:24px;display:block}
.brand-text{font-weight:800;font-size:18px;line-height:1.1}
.brand-text small{display:block;font-size:11px;color:var(--muted);font-weight:500;margin-top:2px}
.who{display:flex;align-items:center;gap:10px;flex-wrap:wrap;font-size:13px;color:var(--muted)}
.who-name{font-weight:700;color:var(--ink)}
.back{display:inline-block;border:1px solid var(--line);background:#fff;border-radius:9px;padding:7px 12px;font-weight:600;font-size:13px;color:var(--deep)}
.back:hover{background:var(--blue-soft);text-decoration:none}
main{padding-top:26px;padding-bottom:26px}
.hero h1{font-size:26px;margin:0 0 8px;letter-spacing:.3px}
.hero p{margin:0;font-size:14px;line-height:1.75;color:var(--muted);max-width:860px}
.card{margin-top:18px;background:#fff;border:1px solid var(--line);border-radius:18px;box-shadow:0 18px 44px rgba(4,60,55,.07);padding:20px 22px}
.sub{font-size:12.5px;color:var(--muted);line-height:1.65;margin:0 0 12px}
.table-wrap{overflow-x:auto;border:1px solid var(--line);border-radius:13px}
table{width:100%;border-collapse:collapse;font-size:13px;min-width:760px}
thead th{text-align:left;font-size:12px;font-weight:700;color:var(--muted);background:#f7fbfa;padding:10px 12px;border-bottom:1px solid var(--line);white-space:nowrap}
tbody td{padding:11px 12px;border-bottom:1px solid #edf3f1;vertical-align:middle;overflow-wrap:anywhere}
tbody tr:last-child td{border-bottom:0}
.uname{font-weight:700;font-size:13.5px}
.display-name{font-weight:600}
.badge{display:inline-block;border-radius:999px;padding:2px 9px;font-size:12px;font-weight:700;line-height:1.7;background:#eef4f3;color:#40545a}
.badge-owner{background:#fdf0d5;color:#8a5a00;border:1px solid #f0dca6}
.badge-admin{background:#e7f1ff;color:#1d4e9e}
.badge-member{background:#eef4f3;color:#40545a}
.badge-on{background:var(--ok-soft);color:var(--ok)}
.badge-off{background:var(--off-soft);color:var(--off)}
.muted{color:var(--muted)}
footer{font-size:12px;color:#8a9aa0;text-align:center;padding:22px 16px 12px}
button{font:inherit;border:1px solid var(--line);border-radius:9px;background:#fff;color:var(--deep);font-size:13px;font-weight:600;padding:8px 13px;cursor:pointer;min-height:36px}
button:hover{background:var(--blue-soft)}
.toolbar{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:12px}
.field{display:flex;flex-direction:column;min-width:0}
.field label{font-size:12.5px;color:var(--muted);margin-bottom:5px;font-weight:600}
.field input{width:100%;min-height:44px;font:16px/1.35 "Microsoft YaHei","PingFang SC",system-ui,sans-serif;border:1.5px solid var(--line);border-radius:10px;padding:10px 11px;color:var(--ink);background:#fff;outline:none}
.field input:focus{border-color:var(--blue);box-shadow:0 0 0 3px rgba(0,133,116,.16)}
.field .help{font-size:11.5px;color:var(--muted);margin-top:4px;line-height:1.5}
.pw-form{display:grid;grid-template-columns:repeat(3,minmax(0,1fr)) auto;gap:12px;align-items:end;margin-top:14px}
.btn-primary{background:var(--blue);border-color:var(--blue);color:#fff;padding:10px 20px;min-height:44px;font-size:14px}
.btn-primary:hover{background:var(--deep)}
.btn-primary:disabled{opacity:.6;cursor:default}
.flash{margin-top:14px;padding:10px 13px;border-radius:11px;border:1px solid var(--line);background:#fff;font-size:13px;line-height:1.6;overflow-wrap:anywhere}
.flash-ok{border-color:#bfe4d2;background:var(--ok-soft);color:var(--ok)}
.flash-err{border-color:#f3c3bd;background:var(--off-soft);color:var(--off)}
@media (max-width:820px){
 .wrap{padding:0 14px}
 main{padding-top:18px}
 .hero h1{font-size:22px}
 .card{padding:16px 14px;border-radius:15px}
 .pw-form{grid-template-columns:1fr}
}
</style>
</head>
<body>
<header class="topbar">
  <div class="wrap bar">
    <a class="brand" href="/" aria-label="LabScope 首页">
      <span class="logo" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none"><path d="M9 3h6M10 3v5.2L5.6 17a3 3 0 0 0 2.7 4.2h7.4a3 3 0 0 0 2.7-4.2L14 8.2V3" stroke="#fff" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/><path d="M7.4 14.4h9.2l1.4 3.1a1.3 1.3 0 0 1-1.2 1.8H7.2A1.3 1.3 0 0 1 6 17.5l1.4-3.1Z" fill="#8ce3d3"/></svg></span>
      <span class="brand-text">LabScope<small>实验室安全分析系统 · 实验室成员</small></span>
    </a>
    <div class="who">
      <span>当前账号：<span class="who-name">__VIEWER_NAME__</span> <span class="badge badge-__VIEWER_ROLE__">__VIEWER_ROLE_LABEL__</span></span>
      __ADMIN_LINK__
      <a class="back" href="/">返回 LabScope</a>
    </div>
  </div>
</header>
<main class="wrap">
  <section class="hero">
    <h1>实验室成员</h1>
    <p>当前实验室人员名单（有账号的）。所有已登录成员均可查看；名单只展示账号的安全公开字段，不包含密码哈希、会话或其它敏感信息。</p>
  </section>
  <section class="card" aria-labelledby="members-title">
    <div class="toolbar">
      <h2 id="members-title" style="font-size:17px;margin:0">当前实验室人员名单</h2>
      <span class="sub" style="margin:0">共 <span id="member-total">__TOTAL__</span> 人</span>
      <span class="sub" id="poll-status" role="status" aria-live="polite" style="margin:0">在线状态每 3 秒自动刷新</span>
      <button type="button" onclick="window.location.reload()">刷新</button>
    </div>
    <div class="table-wrap">
      <table id="members-table">
        <thead>
          <tr>
            <th scope="col">用户名</th>
            <th scope="col">显示名</th>
            <th scope="col">角色</th>
            <th scope="col">账号状态</th>
            <th scope="col">在线状态</th>
            <th scope="col">在线端数</th>
            <th scope="col">最后在线</th>
            <th scope="col">创建时间</th>
          </tr>
        </thead>
        <tbody>
__ROWS__
        </tbody>
      </table>
    </div>
  </section>

  <section class="card" aria-labelledby="change-password-title">
    <h2 id="change-password-title" style="font-size:17px;margin:0">修改我的密码</h2>
    <p class="sub">修改成功后，其他设备与旧会话立即下线；当前设备会自动续期并保持登录。新密码至少 12 个字符。</p>
    <form id="change-password-form" class="pw-form" method="post" action="/api/auth/change_password" autocomplete="off" novalidate>
      <div class="field">
        <label for="current-password">当前密码</label>
        <input id="current-password" name="current_password" type="password" autocomplete="current-password" maxlength="1024" required />
      </div>
      <div class="field">
        <label for="new-password">新密码（至少 12 个字符）</label>
        <input id="new-password" name="new_password" type="password" autocomplete="new-password" minlength="12" maxlength="1024" required />
      </div>
      <div class="field">
        <label for="confirm-password">确认新密码</label>
        <input id="confirm-password" name="confirm_password" type="password" autocomplete="new-password" minlength="12" maxlength="1024" required />
      </div>
      <button type="submit" id="change-password-submit" class="btn-primary">修改密码</button>
    </form>
    <div id="pw-flash" class="flash" role="status" aria-live="polite" hidden></div>
  </section>
  <footer>LabScope · 多账号访问 · 实验室成员名单（只读）</footer>
</main>
<script>
(function () {
  'use strict';
  var csrfToken = '';
  var pollTimer = null;
  var pollBusy = false;
  var pollStatusEl = document.getElementById('poll-status');
  var pwForm = document.getElementById('change-password-form');
  var pwSubmit = document.getElementById('change-password-submit');
  var pwFlash = document.getElementById('pw-flash');

  function readCookie(name) {
    var all = document.cookie ? document.cookie.split('; ') : [];
    for (var i = 0; i < all.length; i++) {
      var pos = all[i].indexOf('=');
      if (pos > 0 && all[i].slice(0, pos) === name) {
        try { return decodeURIComponent(all[i].slice(pos + 1)); }
        catch (err) { return all[i].slice(pos + 1); }
      }
    }
    return '';
  }

  function readJson(response) {
    return response.json().catch(function () { return null; });
  }

  async function refreshCsrf() {
    try {
      var resp = await fetch('/api/auth/status', {
        method: 'GET', credentials: 'same-origin', cache: 'no-store',
        headers: { 'Accept': 'application/json' }
      });
      var data = await readJson(resp);
      if (resp.ok && data && data.authenticated === true && typeof data.csrf_token === 'string') {
        csrfToken = data.csrf_token;
      }
    } catch (err) { /* 保留 cookie 回退，下一次提交会再尝试 */ }
    return csrfToken;
  }

  function setPollStatus(text) {
    if (pollStatusEl) pollStatusEl.textContent = text;
  }

  function formatLastSeen(value) {
    if (value === null || value === undefined || value === '') return '从未在线';
    var n = Number(value);
    if (!isFinite(n)) return '—';
    var d = new Date(n < 1000000000000 ? n * 1000 : n);
    if (isNaN(d.getTime())) return '—';
    function pad(v) { return v < 10 ? '0' + v : String(v); }
    return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate())
      + ' ' + pad(d.getHours()) + ':' + pad(d.getMinutes());
  }

  function applyMembers(members) {
    if (!Array.isArray(members)) return;
    var rows = document.querySelectorAll('#members-table tbody tr[data-user-id]');
    var byId = {};
    for (var i = 0; i < members.length; i++) {
      var item = members[i];
      if (item && item.id !== undefined && item.id !== null) byId[String(item.id)] = item;
    }
    for (var r = 0; r < rows.length; r++) {
      var row = rows[r];
      var member = byId[row.getAttribute('data-user-id')];
      if (!member) continue;
      var online = member.online === true;
      var badge = row.querySelector('.online-badge');
      if (badge) {
        badge.textContent = online ? '在线' : '离线';
        badge.className = 'badge online-badge ' + (online ? 'badge-on' : 'badge-off');
      }
      var devices = row.querySelector('.online-devices');
      if (devices) {
        var n = Number(member.online_devices);
        devices.textContent = (isFinite(n) && n >= 0 ? Math.floor(n) : 0) + ' 端';
      }
      var seen = row.querySelector('.last-seen');
      if (seen) seen.textContent = formatLastSeen(member.last_seen);
    }
    var total = document.getElementById('member-total');
    if (total) total.textContent = String(members.length);
  }

  async function pollMembers() {
    if (pollBusy) return;
    if (document.visibilityState && document.visibilityState !== 'visible') return;
    pollBusy = true;
    try {
      var resp = await fetch('/api/lab_members', {
        method: 'GET', credentials: 'same-origin', cache: 'no-store',
        headers: { 'Accept': 'application/json' }
      });
      var data = await readJson(resp);
      if (resp.status === 401) {
        setPollStatus('登录已失效，请刷新页面后重新登录。');
        return;
      }
      if (!resp.ok || !data || data.ok === false || !Array.isArray(data.members)) {
        setPollStatus('在线状态刷新失败，稍后自动重试。');
        return;
      }
      applyMembers(data.members);
      setPollStatus('在线状态每 3 秒自动刷新');
    } catch (err) {
      setPollStatus('在线状态刷新失败，稍后自动重试。');
    } finally {
      pollBusy = false;
    }
  }

  function showPwFlash(text, kind) {
    if (!pwFlash) return;
    pwFlash.textContent = text || '';
    pwFlash.className = 'flash' + (kind === 'error' ? ' flash-err' : (kind === 'ok' ? ' flash-ok' : ''));
    pwFlash.hidden = !text;
  }

  if (pwForm) {
    pwForm.addEventListener('submit', async function (ev) {
      ev.preventDefault();
      var current = pwForm.elements.current_password.value || '';
      var next = pwForm.elements.new_password.value || '';
      var confirm = pwForm.elements.confirm_password.value || '';
      if (!current) {
        showPwFlash('请输入当前密码。', 'error');
        pwForm.elements.current_password.focus();
        return;
      }
      if (next.length < 12) {
        showPwFlash('新密码至少需要 12 个字符。', 'error');
        pwForm.elements.new_password.focus();
        return;
      }
      if (next !== confirm) {
        showPwFlash('两次输入的新密码不一致。', 'error');
        pwForm.elements.confirm_password.focus();
        return;
      }
      if (pwSubmit) pwSubmit.disabled = true;
      showPwFlash('正在修改密码…', '');
      try {
        var token = csrfToken || readCookie('labscope_csrf');
        if (!token) token = await refreshCsrf();
        var resp = await fetch('/api/auth/change_password', {
          method: 'POST', credentials: 'same-origin', cache: 'no-store',
          headers: {
            'Accept': 'application/json', 'Content-Type': 'application/json',
            'X-CSRF-Token': token || ''
          },
          body: JSON.stringify({ current_password: current, new_password: next })
        });
        var data = await readJson(resp);
        if (resp.status === 401) {
          showPwFlash('登录已失效，请刷新页面后重新登录。', 'error');
          return;
        }
        if (!resp.ok || !data || data.ok === false) {
          var message = (data && typeof data.error === 'string' && data.error)
            ? data.error : ('修改失败（HTTP ' + resp.status + '）');
          showPwFlash(message, 'error');
          return;
        }
        if (data.csrf_token) csrfToken = String(data.csrf_token);
        pwForm.reset();
        showPwFlash('密码已修改，其他设备已下线', 'ok');
        refreshCsrf();
      } catch (err) {
        showPwFlash('网络连接失败，请检查网络后重试。', 'error');
      } finally {
        if (pwSubmit) pwSubmit.disabled = false;
      }
    });
  }

  refreshCsrf();
  pollTimer = setInterval(pollMembers, 3000);
  document.addEventListener('visibilitychange', function () {
    if (document.visibilityState === 'visible') pollMembers();
  });
})();
</script>
</body>
</html>
"""


def _fmt_epoch(value) -> str:
    if value is None:
        return "—"
    try:
        import time as _time
        return _time.strftime("%Y-%m-%d %H:%M", _time.localtime(float(value)))
    except Exception:  # noqa: BLE001
        return "—"


def _member_row(member) -> str:
    """单行名单（所有动态字段先 HTML 转义，防存储型 XSS）。"""
    member = member or {}
    role = str(member.get("role") or "member")
    role_label = _ROLE_LABELS.get(role, role)
    if role not in _ROLE_LABELS:
        role = "member"
    enabled = bool(member.get("enabled"))
    online = bool(member.get("online")) and enabled
    try:
        devices = max(0, int(member.get("online_devices") or 0))
    except (TypeError, ValueError):
        devices = 0
    return (
        '<tr data-role="%s" data-user-id="%s">'
        '<td><span class="uname">%s</span></td>'
        '<td><span class="display-name">%s</span></td>'
        '<td><span class="badge badge-%s">%s</span></td>'
        '<td><span class="badge %s">%s</span></td>'
        '<td><span class="badge %s online-badge">%s</span></td>'
        '<td><span class="online-devices muted">%d 端</span></td>'
        '<td><span class="last-seen muted">%s</span></td>'
        '<td class="muted">%s</td>'
        '</tr>'
    ) % (
        _escape(role),
        _escape(member.get("id") if member.get("id") is not None else ""),
        _escape(member.get("username") or "—"),
        _escape(member.get("display_name") or "—"),
        _escape(role),
        _escape(role_label),
        "badge-on" if enabled else "badge-off",
        "已启用" if enabled else "已停用",
        "badge-on" if online else "badge-off",
        "在线" if online else "离线",
        devices,
        _escape(_fmt_epoch(member.get("last_seen"))),
        _escape(_fmt_epoch(member.get("created_at"))),
    )


def render_members_page(user, members) -> str:
    """渲染 /members 只读成员名单；所有已登录账号可用。"""
    user = user or {}
    role = str(user.get("role") or "")
    display = user.get("display_name") or user.get("username") or "成员"
    roster = list(members or [])
    rows = "\n".join(_member_row(m) for m in roster)
    if not rows:
        rows = '<tr><td colspan="8" class="muted">暂无账号。</td></tr>'
    admin_link = ""
    if role in ("owner", "admin"):
        admin_link = '<a class="back" href="/accounts">账号管理</a>'
    html = _MEMBERS_HTML
    html = html.replace("__VIEWER_NAME__", _escape(display))
    html = html.replace("__VIEWER_ROLE_LABEL__", _escape(_ROLE_LABELS.get(role, role)))
    html = html.replace("__VIEWER_ROLE__", _escape(role if role in _ROLE_LABELS else "member"))
    html = html.replace("__ADMIN_LINK__", admin_link)
    html = html.replace("__TOTAL__", str(len(roster)))
    html = html.replace("__ROWS__", rows)
    return html
