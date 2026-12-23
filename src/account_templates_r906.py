# -*- coding: utf-8 -*-
"""r906 账号模块的自包含 HTML（仅登录页；账号管理由 API + lead 的 UI 负责）。

这里不引入任何外部字体/脚本/图片，CSP 只允许本页内联样式与脚本。
"""

_LOGIN_HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<meta name="robots" content="noindex, nofollow, noarchive" />
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'self'" />
<title>LabScope · 登录</title>
<link rel="icon" href="data:," />
<style>
:root{--blue:#008574;--blue-soft:#e6f7f3;--deep:#036b60;--ink:#0b3b3c;--muted:#5a6b70;--line:#d6e2e0;}
*{box-sizing:border-box}
html,body{min-height:100%}
body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;padding:24px 16px;
 font-family:"Microsoft YaHei","PingFang SC","Noto Sans CJK SC",system-ui,-apple-system,"Segoe UI",sans-serif;
 background:radial-gradient(1200px 600px at 15% 8%,#dff7f1 0%,transparent 60%),radial-gradient(900px 500px at 95% 100%,#e8f4ef 0%,transparent 65%),#f4fbf9;color:var(--ink)}
.card{width:min(440px,100%);background:#fff;border:1px solid var(--line);border-radius:20px;box-shadow:0 24px 60px rgba(4,60,55,.12);overflow:hidden}
.top{padding:30px 26px 8px;display:flex;align-items:center;gap:12px}
.logo{width:46px;height:46px;flex:0 0 46px;border-radius:12px;background:var(--blue);display:flex;align-items:center;justify-content:center}
.logo svg{width:28px;height:28px;display:block}
.brand{font-size:21px;font-weight:800;letter-spacing:.2px;line-height:1.15}
.brand small{display:block;font-size:11.5px;font-weight:500;color:var(--muted);letter-spacing:.4px;margin-top:3px}
.body{padding:14px 26px 26px}
h1{font-size:19px;margin:0 0 6px;letter-spacing:.2px}
p.hint{font-size:13px;line-height:1.7;color:var(--muted);margin:0 0 18px}
label{display:block;font-size:12.5px;color:var(--muted);margin:14px 0 6px}
input[type=password],input[type=text]{width:100%;font:16px/1.4 system-ui,"Microsoft YaHei",sans-serif;border:1.5px solid var(--line);border-radius:10px;padding:12px 13px;color:var(--ink);background:#fff;outline:none}
input:focus{border-color:var(--blue);box-shadow:0 0 0 3px rgba(0,133,116,.16)}
.row{display:flex;gap:8px;align-items:stretch}
.row input{flex:1;min-width:0}
.toggle{border:1px solid var(--line);border-radius:10px;background:#fff;color:var(--deep);font-size:13px;font-weight:600;padding:0 13px;cursor:pointer;white-space:nowrap}
.toggle:hover{background:var(--blue-soft)}
button.go{width:100%;margin-top:18px;border:0;border-radius:10px;background:var(--blue);color:#fff;font-size:16px;font-weight:700;padding:13px 16px;cursor:pointer;letter-spacing:.2px}
button.go:hover{background:var(--deep)}
button.go:disabled{opacity:.65;cursor:default}
.msg{min-height:22px;font-size:13px;line-height:1.55;margin:12px 0 0;color:#b45309}
.msg.err{color:#b42318}
.banner{margin:0 0 14px;padding:10px 12px;border-radius:10px;border:1px solid #f0d58a;background:#fff9e8;font-size:12.5px;line-height:1.65;color:#7a5600}
.note{margin-top:18px;padding-top:14px;border-top:1px solid var(--line);font-size:12px;line-height:1.7;color:var(--muted)}
.note b{color:var(--ink)}
.foot{font-size:11.5px;color:#8a9aa0;text-align:center;padding:0 22px 20px}
</style>
</head>
<body>
<main class="card">
  <div class="top">
    <div class="logo" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none"><path d="M9 3h6M10 3v5.2L5.6 17a3 3 0 0 0 2.7 4.2h7.4a3 3 0 0 0 2.7-4.2L14 8.2V3" stroke="#fff" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/><path d="M7.4 14.4h9.2l1.4 3.1a1.3 1.3 0 0 1-1.2 1.8H7.2A1.3 1.3 0 0 1 6 17.5l1.4-3.1Z" fill="#8ce3d3"/></svg></div>
    <div class="brand">LabScope<small>实验室安全分析系统 · 账号登录</small></div>
  </div>
  <div class="body">
    <h1>登录 LabScope</h1>
    <p class="hint">使用管理员为你创建的账号登录。每一步复核操作都会记录到操作日志中。</p>
    __NO_ACCOUNT_NOTICE__
    <form id="f" autocomplete="on" novalidate>
      <label for="username">用户名</label>
      <input id="username" name="username" type="text" autocomplete="username" autocapitalize="off" spellcheck="false" maxlength="64" placeholder="输入用户名" required autofocus />
      <label for="password">密码</label>
      <div class="row">
        <input id="password" name="password" type="password" autocomplete="current-password" maxlength="1024" placeholder="输入密码" required />
        <button type="button" class="toggle" id="tg" aria-label="显示密码">显示</button>
      </div>
      <button type="submit" class="go" id="go">登录</button>
      <div class="msg" id="m" role="alert" aria-live="assertive"></div>
    </form>
    <div class="note"><b>提醒：</b>本系统只提供辅助复核，结果须经人工判断。请勿共用账号；如忘记密码，请联系管理员重置。密码不会出现在链接或日志中。</div>
  </div>
  <div class="foot">LabScope · 多账号访问</div>
</main>
<script>
(function(){
  var NEXT = __NEXT_JSON__;
  var f=document.getElementById('f'), u=document.getElementById('username'), p=document.getElementById('password');
  var m=document.getElementById('m'), go=document.getElementById('go'), tg=document.getElementById('tg');
  tg.addEventListener('click', function(){
    var show = p.type === 'password';
    p.type = show ? 'text' : 'password';
    tg.textContent = show ? '隐藏' : '显示';
    tg.setAttribute('aria-label', show ? '隐藏密码' : '显示密码');
    p.focus();
  });
  function say(text, err){ m.textContent = text || ''; m.className = err ? 'msg err' : 'msg'; }
  f.addEventListener('submit', async function(e){
    e.preventDefault();
    var username = (u.value || '').trim();
    var password = p.value || '';
    if(!username || !password){ say('请输入用户名和密码。', true); if(!username){u.focus();}else{p.focus();} return; }
    go.disabled = true; go.textContent = '登录中…'; say('', false);
    try{
      var r = await fetch('/api/auth/login', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({username: username, password: password, next: NEXT})
      });
      var d = await r.json().catch(function(){ return {}; });
      if(r.ok && d && d.ok){ go.textContent = '登录成功，正在进入…'; location.replace(d.next || NEXT || '/'); return; }
      if(r.status === 429){ say((d && d.error) || '尝试次数过多，请稍后再试。', true); }
      else if(r.status === 401){ say('用户名或密码错误', true); }
      else { say((d && d.error) || ('登录失败（HTTP ' + r.status + '）'), true); }
      p.value = ''; p.focus();
    }catch(err){ say('网络连接失败，请检查网络后重试。', true); }
    finally{ go.disabled = false; go.textContent = '登录'; }
  });
})();
</script>
</body>
</html>
"""

_NO_ACCOUNT_NOTICE = (
    '<div class="banner" role="status">当前还没有任何账号。请管理员在 LabScope 所在的本机打开 '
    'http://localhost 完成首次设置（创建 OP 群主）；本页面不开放远程初始化。</div>'
)


def render_login_page(next_path="/", *, has_users=True):
    """渲染登录页；next_path 必须是调用方已经 _safe_next 过的可信相对路径。"""
    import json

    next_json = json.dumps(str(next_path or "/")).replace("</", "<\\/")
    return (
        _LOGIN_HTML.replace("__NEXT_JSON__", next_json)
        .replace("__NO_ACCOUNT_NOTICE__", "" if has_users else _NO_ACCOUNT_NOTICE)
    )


# ---------------------------------------------------------------------------
# 首次使用向导（仅在没有 users、Host 与 remote_addr 都是回环时由服务端选择显示）
# ---------------------------------------------------------------------------
_SETUP_HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<meta name="robots" content="noindex, nofollow, noarchive" />
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'self'" />
<title>LabScope · 首次使用</title>
<link rel="icon" href="data:," />
<style>
:root{--blue:#008574;--blue-soft:#e6f7f3;--deep:#036b60;--ink:#0b3b3c;--muted:#5a6b70;--line:#d6e2e0;}
*{box-sizing:border-box}
html,body{min-height:100%}
body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;padding:24px 16px;
 font-family:"Microsoft YaHei","PingFang SC","Noto Sans CJK SC",system-ui,-apple-system,"Segoe UI",sans-serif;
 background:radial-gradient(1200px 600px at 15% 8%,#dff7f1 0%,transparent 60%),radial-gradient(900px 500px at 95% 100%,#e8f4ef 0%,transparent 65%),#f4fbf9;color:var(--ink)}
.card{width:min(460px,100%);background:#fff;border:1px solid var(--line);border-radius:20px;box-shadow:0 24px 60px rgba(4,60,55,.12);overflow:hidden}
.top{padding:30px 26px 8px;display:flex;align-items:center;gap:12px}
.logo{width:46px;height:46px;flex:0 0 46px;border-radius:12px;background:var(--blue);display:flex;align-items:center;justify-content:center}
.logo svg{width:28px;height:28px;display:block}
.brand{font-size:21px;font-weight:800;letter-spacing:.2px;line-height:1.15}
.brand small{display:block;font-size:11.5px;font-weight:500;color:var(--muted);letter-spacing:.4px;margin-top:3px}
.body{padding:14px 26px 26px}
h1{font-size:19px;margin:0 0 6px;letter-spacing:.2px}
p.hint{font-size:13px;line-height:1.7;color:var(--muted);margin:0 0 14px}
label{display:block;font-size:12.5px;color:var(--muted);margin:14px 0 6px}
input[type=password],input[type=text]{width:100%;font:16px/1.4 system-ui,"Microsoft YaHei",sans-serif;border:1.5px solid var(--line);border-radius:10px;padding:12px 13px;color:var(--ink);background:#fff;outline:none}
input:focus{border-color:var(--blue);box-shadow:0 0 0 3px rgba(0,133,116,.16)}
button.go{width:100%;margin-top:18px;border:0;border-radius:10px;background:var(--blue);color:#fff;font-size:16px;font-weight:700;padding:13px 16px;cursor:pointer;letter-spacing:.2px}
button.go:hover{background:var(--deep)}
button.go:disabled{opacity:.65;cursor:default}
.msg{min-height:22px;font-size:13px;line-height:1.55;margin:12px 0 0;color:#b45309}
.msg.err{color:#b42318}
.note{margin-top:18px;padding-top:14px;border-top:1px solid var(--line);font-size:12px;line-height:1.7;color:var(--muted)}
.note b{color:var(--ink)}
.foot{font-size:11.5px;color:#8a9aa0;text-align:center;padding:0 22px 20px}
</style>
</head>
<body>
<main class="card">
  <div class="top">
    <div class="logo" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none"><path d="M9 3h6M10 3v5.2L5.6 17a3 3 0 0 0 2.7 4.2h7.4a3 3 0 0 0 2.7-4.2L14 8.2V3" stroke="#fff" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/><path d="M7.4 14.4h9.2l1.4 3.1a1.3 1.3 0 0 1-1.2 1.8H7.2A1.3 1.3 0 0 1 6 17.5l1.4-3.1Z" fill="#8ce3d3"/></svg></div>
    <div class="brand">LabScope<small>实验室安全分析系统 · 首次使用</small></div>
  </div>
  <div class="body">
    <h1>首次使用：创建 OP（群主）</h1>
    <p class="hint">当前还没有任何账号。请在这里创建第一个 OP（群主）账号；创建成功后会自动登录。其他成员之后由 OP 在账号管理中创建。</p>
    <form id="f" autocomplete="on" novalidate>
      <label for="username">用户名</label>
      <input id="username" name="username" type="text" autocomplete="username" autocapitalize="off" spellcheck="false" maxlength="64" placeholder="2–64 个字符" required autofocus />
      <label for="display_name">显示名（可选）</label>
      <input id="display_name" name="display_name" type="text" autocomplete="name" maxlength="50" placeholder="留空则使用用户名" />
      <label for="password">密码（至少 12 位）</label>
      <input id="password" name="password" type="password" autocomplete="new-password" minlength="12" maxlength="1024" placeholder="至少 12 位" required />
      <label for="confirm_password">确认密码</label>
      <input id="confirm_password" name="confirm_password" type="password" autocomplete="new-password" minlength="12" maxlength="1024" placeholder="再输入一次密码" required />
      <button type="submit" class="go" id="go">创建 OP 并进入 LabScope</button>
      <div class="msg" id="m" role="alert" aria-live="assertive"></div>
    </form>
    <div class="note"><b>仅本机：</b>首次设置只在运行 LabScope 的本机（localhost / 127.0.0.1 / ::1）开放，通过隧道远程访问时不会出现。密码至少 12 位，不会回显或写入日志。</div>
  </div>
  <div class="foot">LabScope · 首次使用向导</div>
</main>
<script>
(function(){
  var f=document.getElementById('f'), u=document.getElementById('username'), d=document.getElementById('display_name');
  var p=document.getElementById('password'), c=document.getElementById('confirm_password');
  var m=document.getElementById('m'), go=document.getElementById('go');
  function say(text, err){ m.textContent = text || ''; m.className = err ? 'msg err' : 'msg'; }
  f.addEventListener('submit', async function(e){
    e.preventDefault();
    var username=(u.value||'').trim(), display=(d.value||'').trim();
    var pw=p.value||'', pw2=c.value||'';
    if(!username){ say('请输入用户名。', true); u.focus(); return; }
    if(pw.length < 12){ say('密码至少需要 12 个字符。', true); p.focus(); return; }
    if(pw !== pw2){ say('两次输入的密码不一致。', true); c.focus(); return; }
    go.disabled=true; go.textContent='创建中…'; say('', false);
    try{
      var r=await fetch('/api/auth/setup', {
        method:'POST', headers:{'Content-Type':'application/json'},
        body:JSON.stringify({username:username, display_name:display, password:pw, confirm_password:pw2})
      });
      var data=await r.json().catch(function(){ return {}; });
      if(r.ok && data && data.ok){ go.textContent='创建成功，正在进入…'; location.replace(data.next || '/'); return; }
      if(r.status === 409){ say('初始化已经完成，请刷新页面登录。', true); }
      else { say((data && data.error) || ('创建失败（HTTP ' + r.status + '）'), true); }
      p.value=''; c.value=''; p.focus();
    }catch(err){ say('网络连接失败，请检查网络后重试。', true); }
    finally{ go.disabled=false; go.textContent='创建 OP 并进入 LabScope'; }
  });
})();
</script>
</body>
</html>
"""


def render_setup_page():
    """仅由 accounts_r906 在空库 + 本机请求时返回；不含任何外部资源。"""
    return _SETUP_HTML
