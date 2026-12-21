// r868 真实浏览器验证：提示词模板（内置预设 + 我的模板）
// Edge headless + CDP；隔离临时项目（D:\XHHinfo\tmp\r868_prompt_presets），不读写真实 configs。
// 用法（项目根目录）：
//   "C:\Users\25486\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe" reports/fusion/qa/prompt_presets_r868_verify.mjs
// 产出：reports/fusion/qa/PRESETS_R868.json + reports/fusion/qa/prompt_presets_r868_shots/*.png
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';

const ROOT = 'D:\\XHHinfo\\projects\\lab-safety-agent-v0.1';
const QA_DIR = path.join(ROOT, 'reports', 'fusion', 'qa');
const SHOT_DIR = path.join(QA_DIR, 'prompt_presets_r868_shots');
const OUT_JSON = path.join(QA_DIR, 'PRESETS_R868.json');
const TMP = path.join('D:\\XHHinfo\\tmp', 'r868_prompt_presets');
const PROJ = path.join(TMP, 'proj');
const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const PY = path.join(ROOT, '.venv', 'Scripts', 'python.exe');
const DESKTOP = { width: 1440, height: 900 };
const MOBILE = { width: 390, height: 844 };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function freePort() {
  return new Promise((res, rej) => {
    const s = net.createServer();
    s.listen(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => res(p)); });
    s.on('error', rej);
  });
}

let BASE = '';
let ws = null;
let nextId = 0;
let edgeProc = null;
let serverProc = null;
const pending = new Map();
const httpErrors = [];
const consoleErrors = [];
const exceptions = [];
const requests = [];
const screenshots = [];
const findings = [];

function send(method, params = {}) {
  return new Promise((resolve, reject) => {
    const id = ++nextId;
    const timer = setTimeout(() => { if (pending.has(id)) { pending.delete(id); reject(new Error('CDP timeout: ' + method)); } }, 30000);
    pending.set(id, { resolve: (m) => { clearTimeout(timer); m.error ? reject(new Error(method + ': ' + JSON.stringify(m.error))) : resolve(m.result || {}); } });
    ws.send(JSON.stringify({ id, method, params }));
  });
}
async function ev(expression) {
  const r = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
  if (r.exceptionDetails) throw new Error('page JS: ' + JSON.stringify(r.exceptionDetails).slice(0, 900));
  return r.result ? r.result.value : undefined;
}
async function evJSON(expression) {
  const v = await ev(expression);
  return v === undefined || v === null ? v : JSON.parse(v);
}
async function waitFor(expr, timeout = 12000, label = '') {
  const t0 = Date.now(); let last;
  while (Date.now() - t0 < timeout) {
    try { const v = await ev(expr); if (v) return v; last = v; } catch (e) { last = String(e); }
    await sleep(120);
  }
  throw new Error('waitFor timeout: ' + (label || expr) + ' last=' + JSON.stringify(last));
}
function onMessage(m) {
  if (m.id && pending.has(m.id)) { const { resolve } = pending.get(m.id); pending.delete(m.id); resolve(m); return; }
  const p = m.params || {};
  if (m.method === 'Runtime.exceptionThrown') {
    const d = p.exceptionDetails || {};
    exceptions.push(String((d.exception && (d.exception.description || d.exception.value)) || d.text || '').slice(0, 800));
  } else if (m.method === 'Runtime.consoleAPICalled' && ['error', 'assert'].includes(p.type)) {
    consoleErrors.push((p.args || []).map((a) => (a.value !== undefined ? String(a.value) : (a.description || a.type || ''))).join(' ').slice(0, 500));
  } else if (m.method === 'Log.entryAdded' && (p.entry || {}).level === 'error') {
    consoleErrors.push('log: ' + String((p.entry || {}).text || '').slice(0, 400));
  } else if (m.method === 'Network.requestWillBeSent') {
    const r = p.request || {};
    if (!/^(data|blob|about):/.test(r.url || '')) {
      requests.push({ method: r.method || 'GET', url: String(r.url || '').replace(BASE, ''), type: p.type || '' });
    }
  } else if (m.method === 'Network.responseReceived') {
    const r = p.response || {};
    if (r.status >= 400) httpErrors.push({ status: r.status, url: String(r.url || '').replace(BASE, '') });
  }
}

async function rectOf(sel) {
  return evJSON(`(() => {
    const el = document.querySelector(${JSON.stringify(sel)});
    if (!el) return JSON.stringify({ok:false});
    el.scrollIntoView({block:'center', inline:'center', behavior:'instant'});
    const r = el.getBoundingClientRect(), cs = getComputedStyle(el);
    const x = Math.round(r.left + r.width/2), y = Math.round(r.top + r.height/2);
    const top = document.elementFromPoint(x, y);
    return JSON.stringify({ok:true, x, y, vis: r.width>2 && r.height>2 && cs.display!=='none' && cs.visibility!=='hidden',
      disabled: !!el.disabled, text: (el.innerText||'').trim().slice(0,120),
      covered: !(top===el || el.contains(top) || (top && top.contains(el))), topTag: top ? top.tagName+'#'+top.id+'.'+top.className : ''});
  })()`);
}
async function click(sel, label = sel) {
  const r = await rectOf(sel);
  if (!r.ok) throw new Error('click: not found ' + label + ' (' + sel + ')');
  if (!r.vis || r.disabled) throw new Error('click: not clickable ' + label + ' ' + JSON.stringify(r));
  if (r.covered) throw new Error('click: covered ' + label + ' ' + JSON.stringify(r));
  await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: r.x, y: r.y });
  await send('Input.dispatchMouseEvent', { type: 'mousePressed', x: r.x, y: r.y, button: 'left', clickCount: 1 });
  await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: r.x, y: r.y, button: 'left', clickCount: 1 });
  findings.push({ click: label });
  return r;
}
async function screenshot(name) {
  await sleep(280);
  const r = await send('Page.captureScreenshot', { format: 'png' });
  const file = path.join(SHOT_DIR, name + '.png');
  fs.writeFileSync(file, Buffer.from(r.data, 'base64'));
  screenshots.push({ name, file, bytes: fs.statSync(file).size });
}
function assert(cond, msg) {
  if (!cond) throw new Error('ASSERT: ' + msg);
  findings.push({ assert: msg, ok: true });
}
async function apiJson(url, opts) {
  const res = await fetch(BASE + url, opts);
  const data = await res.json();
  return { status: res.status, data };
}
async function setVal(id, value) {
  return ev(`(() => { const el = document.getElementById(${JSON.stringify(id)}); el.value = ${JSON.stringify(value)}; el.dispatchEvent(new Event('input', {bubbles:true})); return el.value.length; })()`);
}

function buildTempProject() {
  fs.rmSync(TMP, { recursive: true, force: true });
  fs.mkdirSync(PROJ, { recursive: true });
  for (const d of ['ui', 'config', 'configs', 'knowledge', 'rules', 'versions', 'memory', 'plugins']) {
    const src = path.join(ROOT, d);
    if (fs.existsSync(src)) fs.cpSync(src, path.join(PROJ, d), { recursive: true });
  }
  // 隔离副本：用户模板清零，去掉可能存在的 .bak；不复制 .env / 真实 Key。
  const cfgPath = path.join(PROJ, 'configs', 'prompt_templates.json');
  const cfg = JSON.parse(fs.readFileSync(cfgPath, 'utf8'));
  cfg.user_templates = [];
  fs.writeFileSync(cfgPath, JSON.stringify(cfg, null, 2) + '\n');
  fs.rmSync(cfgPath + '.bak', { force: true });
  fs.mkdirSync(path.join(PROJ, 'reports', 'sessions'), { recursive: true });
  fs.mkdirSync(path.join(PROJ, 'reports', 'uploads'), { recursive: true });
}

async function startServer(port) {
  const lines = [
    'import sys',
    `sys.path.insert(0, r'${path.join(ROOT, 'app')}')`,
    `sys.path.insert(0, r'${path.join(ROOT, 'src')}')`,
    'from pathlib import Path',
    'from server import create_app',
    `app = create_app(Path(r'${PROJ}'))`,
    `app.run(host='127.0.0.1', port=${port}, threaded=True, use_reloader=False)`,
  ];
  const env = { ...process.env, SAFETY_LLM_API_KEY: '', SAFETY_LLM_BASE_URL: '', SAFETY_LLM_MODEL: '', SAFETY_LLM_IMAGE_FORMAT: '' };
  serverProc = spawn(PY, ['-c', lines.join('\n')], { cwd: PROJ, stdio: 'ignore', env });
  for (let i = 0; i < 160; i++) {
    try {
      const res = await fetch(BASE + '/api/prompt_templates');
      if (res.ok) return;
    } catch (e) { /* retry */ }
    await sleep(250);
  }
  throw new Error('temp server not ready at ' + BASE);
}

async function startEdge(cdpPort) {
  const userDir = fs.mkdtempSync(path.join(os.tmpdir(), 'r868-edge-'));
  edgeProc = spawn(EDGE, [
    '--headless=new', '--disable-gpu', '--no-sandbox', '--disable-extensions',
    '--no-first-run', '--no-default-browser-check', '--disable-background-networking',
    '--disable-component-update', '--disable-sync', '--mute-audio',
    '--window-size=' + DESKTOP.width + ',' + DESKTOP.height,
    '--remote-debugging-port=' + cdpPort, '--user-data-dir=' + userDir, 'about:blank',
  ], { stdio: 'ignore' });
  let version = null;
  for (let i = 0; i < 120; i++) {
    try { const r = await fetch('http://127.0.0.1:' + cdpPort + '/json/version'); if (r.ok) { version = await r.json(); break; } } catch (e) { /* retry */ }
    await sleep(200);
  }
  if (!version) throw new Error('CDP endpoint not ready');
  const tab = await (await fetch('http://127.0.0.1:' + cdpPort + '/json/new?about:blank', { method: 'PUT' })).json();
  ws = new WebSocket(tab.webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
  ws.onmessage = (e) => onMessage(JSON.parse(e.data));
  await send('Page.enable'); await send('Runtime.enable'); await send('Log.enable'); await send('Network.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: DESKTOP.width, height: DESKTOP.height, deviceScaleFactor: 1, mobile: false });
  return version;
}

async function openTemplatesFromSettings() {
  await waitFor("typeof state !== 'undefined' && document.querySelector('#tab-settings')", 25000, 'page booted');
  await click('#tab-settings', 'tab-settings');
  await waitFor("!$('panel-settings').hidden", 6000, 'settings panel visible');
  await click('#settingsOpenPrompts', 'settingsOpenPrompts');
  await waitFor("$('promptTemplates').open === true && state.ptLoaded === true && state.ptTemplates.length >= 7", 12000, 'prompt dialog loaded');
  await sleep(200);
}

async function layoutSnapshot() {
  return evJSON(`JSON.stringify((() => {
    const d = $('promptTemplates');
    const dr = d.getBoundingClientRect();
    const body = d.querySelector('.dialog-body');
    const br = body.getBoundingClientRect();
    const els = Array.from(d.querySelectorAll('*')).filter(el => {
      const r = el.getBoundingClientRect();
      return r.width > 0 && (r.right > window.innerWidth + 1 || r.left < -1);
    }).slice(0, 8).map(el => el.tagName + '#' + el.id + '.' + String(el.className).slice(0,40) + '@' + Math.round(el.getBoundingClientRect().left) + ',' + Math.round(el.getBoundingClientRect().right));
    return {
      innerWidth: window.innerWidth, innerHeight: window.innerHeight,
      docScrollWidth: document.documentElement.scrollWidth, bodyScrollWidth: document.body.scrollWidth,
      dialog: { open: d.open, left: Math.round(dr.left), right: Math.round(dr.right), width: Math.round(dr.width), top: Math.round(dr.top), bottom: Math.round(dr.bottom) },
      dialogBody: { left: Math.round(br.left), right: Math.round(br.right), clientWidth: body.clientWidth, scrollWidth: body.scrollWidth, clientHeight: body.clientHeight, scrollHeight: body.scrollHeight },
      overflowing: els,
    };
  })())`);
}

function assertNoHorizontalOverflow(snap, label) {
  assert(snap.docScrollWidth <= snap.innerWidth + 1, `${label}: document scrollWidth ${snap.docScrollWidth} <= innerWidth ${snap.innerWidth}`);
  assert(snap.dialog.left >= -1 && snap.dialog.right <= snap.innerWidth + 1, `${label}: dialog within viewport (${snap.dialog.left}..${snap.dialog.right} / ${snap.innerWidth})`);
  assert(snap.dialogBody.scrollWidth <= snap.dialogBody.clientWidth + 1, `${label}: dialog-body scrollWidth ${snap.dialogBody.scrollWidth} <= clientWidth ${snap.dialogBody.clientWidth}`);
  assert(snap.overflowing.length === 0, `${label}: no descendant outside viewport: ${JSON.stringify(snap.overflowing)}`);
}

async function main() {
  fs.mkdirSync(SHOT_DIR, { recursive: true });
  fs.rmSync(OUT_JSON, { force: true });
  buildTempProject();
  const port = await freePort();
  BASE = 'http://127.0.0.1:' + port;
  const cdpPort = await freePort();
  await startServer(port);
  const version = await startEdge(cdpPort);
  const evidence = { ok: false, at: new Date().toISOString(), base: BASE, browser: version.Browser, edge: 'headless CDP' };

  try {
    await send('Page.navigate', { url: BASE + '/' });
    await openTemplatesFromSettings();
    assert(await ev("typeof openPromptTemplates === 'function' && typeof loadPromptTemplates === 'function'"), 'prompt template JS handlers are global functions');
    assert(await ev("document.querySelectorAll('#promptTemplates [data-pt-filter]').length === 3"), '3 filter buttons present');

    // ---------- 1) 内置列表（桌面）
    const list1 = await evJSON(`JSON.stringify({
      filter: state.ptFilter,
      counts: { all: document.querySelector('[data-pt-count="all"]').innerText.trim(), builtin: document.querySelector('[data-pt-count="builtin"]').innerText.trim(), user: document.querySelector('[data-pt-count="user"]').innerText.trim() },
      cards: Array.from(document.querySelectorAll('#ptList .pt-card')).map(c => ({
        id: c.dataset.ptCard, title: (c.querySelector('.pt-card-title')||{}).innerText||'',
        badges: Array.from(c.querySelectorAll('.pt-badge')).map(b=>b.innerText.trim()),
        actions: Array.from(c.querySelectorAll('[data-pt-action]')).map(b=>b.dataset.ptAction),
        meta: (c.querySelector('.pt-meta')||{}).innerText||'',
      })),
      dialogOpen: $('promptTemplates').open,
      focused: document.activeElement ? (document.activeElement.id || document.activeElement.tagName) : '',
    })`);
    assert(list1.dialogOpen === true, 'dialog is open');
    assert(list1.counts.all === '7' && list1.counts.builtin === '7' && list1.counts.user === '0', 'counts: 7 total / 7 builtin / 0 user: ' + JSON.stringify(list1.counts));
    assert(list1.cards.length === 7, '7 builtin cards rendered');
    assert(list1.cards.every(c => c.actions.includes('view') && c.actions.includes('copy') && !c.actions.includes('edit') && !c.actions.includes('delete')), 'builtin cards only offer view + copy (read-only)');
    assert(list1.cards.some(c => c.id === 'risk_v31_default' && c.badges.some(b => b.includes('风险盲评'))), 'risk_v31_default shows 风险盲评 task badge');
    assert(list1.cards.some(c => c.id === 'bbox_v3_container' && c.badges.some(b => b.includes('容器框'))), 'bbox_v3_container shows 容器框 task badge');
    assert(list1.cards.filter(c => c.badges.some(b => b.includes('内置'))).length === 7, 'all 7 cards carry 内置 badge');
    const listSnap = await layoutSnapshot();
    assertNoHorizontalOverflow(listSnap, 'desktop list');
    await screenshot('01_desktop_list_7_builtin');

    // ---------- 2) 点开全文（v31 全文逐字，无溢出）
    await click('[data-pt-action="view"][data-pt-id="risk_v31_default"]', 'view risk_v31_default');
    await waitFor("!!document.querySelector('.pt-card.is-open .pt-full')", 6000, 'full text shown');
    const full1 = await evJSON(`JSON.stringify((() => {
      const pre = document.querySelector('.pt-card.is-open .pt-full');
      const tpl = state.ptTemplates.find(t => t.id === 'risk_v31_default');
      // HTML 解析器会把 CRLF 规范化为 LF（textarea 也一样）；v31 源文件为 CRLF，磁盘/API 仍是逐字原文。
      const norm = tpl.text.replace(/\\r\\n/g, '\\n');
      const r = pre.getBoundingClientRect();
      return { len: pre.textContent.length, modelLen: norm.length, equal: pre.textContent === norm,
        rawLen: tpl.text.length, crlf: tpl.text.includes('\\r\\n'),
        startsV31: pre.textContent.startsWith('你是实验室图像风险 reviewer'),
        hasFinalCheck: pre.textContent.includes('最终自检') && pre.textContent.includes('Stage 1 候选'),
        preLeft: Math.round(r.left), preRight: Math.round(r.right), preScrollWidth: pre.scrollWidth, preClientWidth: pre.clientWidth,
        expandBtnText: (document.querySelector('.pt-card.is-open [data-pt-action="view"]')||{}).innerText || '' };
    })())`);
    assert(full1.equal === true && full1.len === full1.modelLen && full1.len > 5000, 'expanded view shows the full v31 text (newline-normalized, ' + full1.len + ' chars)');
    assert(full1.rawLen === 5478 && full1.crlf === true && full1.rawLen - full1.len === 84, 'state/API v31 text keeps source CRLF verbatim (5478 chars raw, 84 CRLF normalized in HTML)');
    assert(full1.startsV31 && full1.hasFinalCheck, 'v31 full text starts with reviewer line and includes Stage 1 / 最终自检 guard');
    assert(full1.preScrollWidth <= full1.preClientWidth + 1, 'full-text <pre> has no horizontal overflow');
    assert(full1.expandBtnText.includes('收起全文'), 'view button toggles to 收起全文');
    const fullSnap = await layoutSnapshot();
    assertNoHorizontalOverflow(fullSnap, 'desktop full text');
    await ev("document.querySelector('.pt-card.is-open .pt-full').scrollIntoView({block:'start'})");
    await screenshot('02_desktop_v31_full_text');

    // ---------- 3) 复制内置 → 我的模板（走 /copy API）→ 编辑器
    await ev("document.querySelector('.pt-card [data-pt-action=\"copy\"]').scrollIntoView({block:'center'})");
    await click('[data-pt-action="copy"][data-pt-id="risk_v31_default"]', 'copy risk_v31_default');
    await waitFor("state.ptBusy === false && state.ptTemplates.length === 8 && !$('ptEditor').hidden && !!$('ptName')", 10000, 'copy created editor opened');
    const builtinText = await ev("state.ptTemplates.find(t => t.id === 'risk_v31_default').text");
    const normBuiltin = builtinText.replace(/\r\n/g, '\n');
    const copyState = await evJSON(`JSON.stringify((() => {
      const u = state.ptTemplates.find(t => !t.builtin);
      return { filter: state.ptFilter, userCount: state.ptTemplates.filter(t=>!t.builtin).length,
        userId: u.id, userName: u.name, userBuiltin: u.builtin, userLen: u.text.length, builtinLen: state.ptTemplates.find(t=>t.id==='risk_v31_default').text.length,
        userTextEqualBuiltin: u.text === state.ptTemplates.find(t=>t.id==='risk_v31_default').text,
        cards: document.querySelectorAll('#ptList .pt-card').length,
        editorName: $('ptName').value, editorTask: $('ptTask').value, editorProvider: $('ptProvider').value, editorModel: $('ptModel').value,
        editorTextLen: $('ptText').value.length,
        editorTextEqualsNormalized: $('ptText').value === state.ptTemplates.find(t=>t.id==='risk_v31_default').text.replace(/\\r\\n/g, '\\n'),
        countText: $('ptCount').innerText.trim(),
        msg: (document.querySelector('#ptMsg .banner')||{}).innerText || '',
        cardBadges: Array.from(document.querySelectorAll('#ptList .pt-card .pt-badge')).map(b=>b.innerText.trim()),
        cardActions: Array.from(document.querySelectorAll('#ptList .pt-card [data-pt-action]')).map(b=>b.dataset.ptAction),
      };
    })())`);
    assert(copyState.userCount === 1 && copyState.userId.startsWith('user_') && copyState.userBuiltin === false, 'copy created one user_* template');
    assert(copyState.userName.endsWith('（副本）'), 'copy default name ends with （副本）: ' + copyState.userName);
    assert(copyState.userTextEqualBuiltin === true, 'copy text equals builtin text in state/API');
    assert(copyState.editorTextEqualsNormalized === true && copyState.editorTextLen === normBuiltin.length, 'textarea shows full text (CRLF normalized to LF by HTML textarea, ' + copyState.editorTextLen + ' chars)');
    assert(copyState.builtinLen - copyState.editorTextLen === 84, 'only 84 CR chars differ between source CRLF text and textarea value');
    assert(copyState.filter === 'user' && copyState.cards === 1, 'after copy the 我的模板 filter shows exactly the new copy');
    assert(copyState.editorName === copyState.userName && copyState.editorTask === 'risk', 'editor prefilled from copy');
    assert(copyState.editorProvider === 'commandcode' && copyState.editorModel === 'deepseek/deepseek-v4.1-flash', 'editor prefilled provider/model from builtin');
    assert(copyState.countText.startsWith(String(normBuiltin.length) + ' / 20000'), 'char counter reflects textarea text length: ' + copyState.countText);
    assert(copyState.msg.includes('已复制为我的模板') && copyState.msg.includes('user_'), 'copy success message shown');
    assert(copyState.cardActions.includes('edit') && copyState.cardActions.includes('delete'), 'user card offers edit + delete');
    await screenshot('03_desktop_copy_editor');

    // ---------- 4) 编辑 textarea 名称/正文（含 HTML 探针）→ 保存
    const editedName = '浏览器验证 · 我的风险提示词';
    const editedText = normBuiltin + '\n\n【浏览器验证补充】只输出 JSON；证据 <b id="ptXssProbe">不应成为元素</b> 与 & 符号。';
    await setVal('ptName', editedName);
    await setVal('ptProvider', 'commandcode');
    await setVal('ptModel', 'deepseek/deepseek-v4.1-flash');
    await setVal('ptNotes', 'r868 浏览器验证：复制内置后编辑保存');
    await setVal('ptText', editedText);
    assert((await ev("$('ptCount').innerText.trim()")) === `${editedText.length} / 20000`, 'counter updates on textarea input');
    await click('#ptSave', 'save user template');
    await waitFor(`state.ptBusy === false && $('ptEditor').hidden && state.ptTemplates.some(t => t.name === ${JSON.stringify(editedName)})`, 12000, 'saved user template appears');
    const afterSave = await evJSON(`JSON.stringify((() => {
      const u = state.ptTemplates.find(t => t.name === ${JSON.stringify(editedName)});
      return { filter: state.ptFilter, userCount: state.ptTemplates.filter(t=>!t.builtin).length, userId: u.id,
        len: u.text.length, textEqual: u.text === ${JSON.stringify(editedText)}, notes: u.notes, provider: u.provider, model: u.model,
        cards: document.querySelectorAll('#ptList .pt-card').length,
        cardTitle: (document.querySelector('#ptList .pt-card-title')||{}).innerText||'',
        msg: (document.querySelector('#ptMsg .banner')||{}).innerText||'',
        editorHidden: $('ptEditor').hidden };
    })())`);
    assert(afterSave.filter === 'user' && afterSave.cards === 1 && afterSave.userCount === 1, 'saved template appears under 我的模板');
    assert(afterSave.textEqual === true && afterSave.len === editedText.length, 'saved text equals edited textarea content');
    assert(afterSave.cardTitle === editedName && afterSave.msg.includes('已保存到「我的模板」'), 'card title + save message reflect edited name');
    assert(afterSave.editorHidden === true, 'editor closes after save');
    assert(afterSave.notes.includes('浏览器验证') && afterSave.provider === 'commandcode', 'notes/provider persisted');
    const savedId = afterSave.userId;

    // 落盘 + API 验证
    const apiFull = await apiJson('/api/prompt_templates?full=1');
    const savedApi = apiFull.data.templates.find(t => t.id === savedId);
    const builtinApi = apiFull.data.templates.find(t => t.id === 'risk_v31_default');
    assert(apiFull.data.builtin_count === 7 && apiFull.data.user_count === 1, 'API after save: builtin 7 / user 1');
    assert(savedApi && savedApi.text === editedText && savedApi.name === editedName, 'API returns edited user template');
    assert(builtinApi.text === builtinText, 'builtin v31 text unchanged after editing copy');
    const diskCfg = JSON.parse(fs.readFileSync(path.join(PROJ, 'configs', 'prompt_templates.json'), 'utf8'));
    assert(diskCfg.user_templates.length === 1 && diskCfg.user_templates[0].text === editedText, 'disk configs/prompt_templates.json user_templates persisted edited text');
    assert(diskCfg.templates.find(t => t.id === 'risk_v31_default').text === builtinText, 'disk builtin v31 text unchanged');
    assert(fs.existsSync(path.join(PROJ, 'configs', 'prompt_templates.json.bak')), '.bak backup created next to config');
    const diskBak = JSON.parse(fs.readFileSync(path.join(PROJ, 'configs', 'prompt_templates.json.bak'), 'utf8'));
    assert(diskBak.user_templates.length === 1 && diskBak.user_templates[0].text === builtinText, '.bak holds the previous version (the copy before editing)');
    await screenshot('04_desktop_saved_user_template');

    // ---------- 5) 查看用户全文：HTML 被转义（无 XSS 注入）
    await click(`[data-pt-action="view"][data-pt-id="${savedId}"]`, 'view saved user template');
    await waitFor("!!document.querySelector('.pt-card.is-open .pt-full')", 6000, 'user full text shown');
    const xss = await evJSON(`JSON.stringify({
      injectedEl: !!document.querySelector('#ptList #ptXssProbe'),
      xssFlag: typeof window.__ptXss,
      literalShown: document.querySelector('.pt-card.is-open .pt-full').textContent.includes('<b id="ptXssProbe">不应成为元素</b>'),
      equalsEdited: document.querySelector('.pt-card.is-open .pt-full').textContent === ${JSON.stringify(editedText)},
    })`);
    assert(xss.injectedEl === false && xss.xssFlag === 'undefined', 'HTML in template text is escaped, no element injected / no JS executed');
    assert(xss.literalShown === true && xss.equalsEdited === true, 'escaped HTML is displayed literally in the full-text view');
    await screenshot('05_desktop_user_full_text_escaped');

    // ---------- 6) 刷新页面：我的模板仍在（持久化）→ 二次确认删除
    await send('Page.reload');
    await openTemplatesFromSettings();
    assert(await ev("state.ptTemplates.length === 8 && state.ptTemplates.some(t => !t.builtin && t.name === " + JSON.stringify(editedName) + ")"), 'after page reload, my template is still listed');
    await click('[data-pt-filter="user"]', 'filter user');
    await waitFor("document.querySelectorAll('#ptList .pt-card').length === 1", 5000, 'user filter shows 1 card');
    assert((await ev("document.querySelector('#ptList .pt-card [data-pt-action=\"delete\"]').innerText.trim()")) === '删除', 'delete button initially says 删除');
    await click(`[data-pt-action="delete"][data-pt-id="${savedId}"]`, 'delete click 1 (arm)');
    await waitFor("document.querySelector('#ptList .pt-card [data-pt-action=\"delete\"]').dataset.armed === '1'", 4000, 'delete armed');
    const armed = await evJSON(`JSON.stringify({ armedText: document.querySelector('#ptList .pt-card [data-pt-action="delete"]').innerText.trim(),
      stillThere: state.ptTemplates.some(t => t.id === ${JSON.stringify(savedId)}), msg: (document.querySelector('#ptMsg .banner')||{}).innerText||'' })`);
    assert(armed.armedText.includes('确认删除') && armed.stillThere === true, 'first delete click only arms confirmation; template not deleted yet');
    assert(armed.msg.includes('再点一次'), 'first delete click explains the second confirmation');
    await screenshot('06_desktop_delete_armed');
    await click(`[data-pt-action="delete"][data-pt-id="${savedId}"]`, 'delete click 2 (confirm)');
    await waitFor("state.ptBusy === false && state.ptTemplates.length === 7 && !state.ptTemplates.some(t => !t.builtin)", 10000, 'user template deleted');
    const afterDelete = await evJSON(`JSON.stringify({ cards: document.querySelectorAll('#ptList .pt-card').length,
      empty: (document.querySelector('#ptList .pt-empty')||{}).innerText||'', msg: (document.querySelector('#ptMsg .banner')||{}).innerText||'' })`);
    assert(afterDelete.cards === 0 && afterDelete.empty.includes('还没有我的模板'), 'after delete, 我的模板 shows empty state');
    assert(afterDelete.msg.includes('已删除'), 'delete success message shown');
    assert((await apiJson('/api/prompt_templates')).data.user_count === 0, 'API user_count back to 0 after delete');
    await screenshot('07_desktop_after_delete');

    // ---------- 7) 新建我的模板 + 编辑已有（id 不变）
    await click('#ptNew', 'new template');
    await waitFor("!$('ptEditor').hidden && $('ptName').value === '' && $('ptText').value === ''", 4000, 'new editor opened');
    await setVal('ptName', '新建测试 · 容器框提示词');
    await setVal('ptTask', 'bbox');
    await setVal('ptProvider', 'ollama');
    await setVal('ptModel', 'qwen2.5vl:3b');
    await setVal('ptText', '只输出 JSON：{"boxes":[]}');
    await click('#ptSave', 'save new template');
    await waitFor("state.ptBusy === false && $('ptEditor').hidden && state.ptTemplates.some(t => t.name === '新建测试 · 容器框提示词')", 10000, 'new template saved');
    const newTpl = await ev("JSON.stringify(state.ptTemplates.find(t => t.name === '新建测试 · 容器框提示词'))");
    const newObj = JSON.parse(newTpl);
    assert(newObj.task === 'bbox' && newObj.provider === 'ollama' && newObj.model === 'qwen2.5vl:3b' && newObj.text === '只输出 JSON：{"boxes":[]}', 'new template saved with bbox task + provider/model/text');
    await click(`[data-pt-action="edit"][data-pt-id="${newObj.id}"]`, 'edit new template');
    await waitFor("!$('ptEditor').hidden && $('ptName').value === '新建测试 · 容器框提示词'", 4000, 'edit editor prefilled');
    await setVal('ptText', '只输出 JSON：{"boxes":[]}\n只框独立容器。');
    await click('#ptSave', 'save edit');
    await waitFor("state.ptBusy === false && $('ptEditor').hidden && state.ptTemplates.some(t => t.id === " + JSON.stringify(newObj.id) + " && t.text.includes('只框独立容器'))", 10000, 'edit saved');
    const editedNew = await ev("JSON.stringify(state.ptTemplates.find(t => t.id === " + JSON.stringify(newObj.id) + "))");
    assert(JSON.parse(editedNew).text.endsWith('只框独立容器。'), 'editing existing template updates text');
    assert(state_pt_user_count(await apiJson('/api/prompt_templates')) === 1, 'still 1 user template after edit (id unchanged)');
    // 清理：二次确认删除
    await click(`[data-pt-action="delete"][data-pt-id="${newObj.id}"]`, 'delete new click 1');
    await waitFor("document.querySelector('#ptList .pt-card [data-pt-action=\"delete\"]').dataset.armed === '1'", 4000, 'delete new armed');
    await click(`[data-pt-action="delete"][data-pt-id="${newObj.id}"]`, 'delete new click 2');
    await waitFor("state.ptBusy === false && state.ptTemplates.length === 7", 10000, 'new template deleted');

    // ---------- 8) 手机 390px：列表 / 全文 / 编辑区均不横向溢出
    await send('Emulation.setDeviceMetricsOverride', { width: MOBILE.width, height: MOBILE.height, deviceScaleFactor: 2, mobile: true });
    await send('Page.reload');
    await waitFor("typeof state !== 'undefined' && document.querySelector('#navToggle') && window.innerWidth === 390", 25000, 'mobile page booted');
    await click('#navToggle', 'mobile navToggle');
    await waitFor("document.body.classList.contains('nav-open')", 4000, 'mobile nav opened');
    await click('#tab-settings', 'mobile tab-settings');
    await waitFor("!$('panel-settings').hidden", 6000, 'mobile settings panel visible');
    // switchPage() 在窄屏选中 tab 后自动 setNav(false)，无需再点 closeNav。
    await waitFor("!document.body.classList.contains('nav-open')", 4000, 'mobile nav auto-closed after tab select');
    await click('#settingsOpenPrompts', 'mobile settingsOpenPrompts');
    await waitFor("$('promptTemplates').open === true && state.ptLoaded === true && state.ptTemplates.length === 7", 12000, 'mobile prompt dialog loaded');
    await ev("document.querySelector('#ptList').scrollIntoView({block:'start'})");
    await sleep(250);
    const mobileList = await layoutSnapshot();
    assert(mobileList.innerWidth === 390, 'mobile viewport is 390px');
    assertNoHorizontalOverflow(mobileList, 'mobile 390 list');
    const mCards = await evJSON(`JSON.stringify(Array.from(document.querySelectorAll('#ptList .pt-card')).map(c => { const r=c.getBoundingClientRect(); return {id:c.dataset.ptCard,left:Math.round(r.left),right:Math.round(r.right),width:Math.round(r.width)}; }))`);
    assert(mCards.length === 7 && mCards.every(c => c.left >= 0 && c.right <= 391 && c.width <= 391), 'mobile 390: all 7 cards fit within viewport: ' + JSON.stringify(mCards.map(c => [c.left, c.right])));
    await screenshot('08_mobile_390_list');

    await click('[data-pt-action="view"][data-pt-id="risk_v31_default"]', 'mobile view v31');
    await waitFor("!!document.querySelector('.pt-card.is-open .pt-full')", 6000, 'mobile full text shown');
    await ev("document.querySelector('.pt-card.is-open .pt-full').scrollIntoView({block:'start'})");
    await sleep(250);
    const mobileFull = await layoutSnapshot();
    assertNoHorizontalOverflow(mobileFull, 'mobile 390 full text');
    const mPre = await evJSON(`JSON.stringify((() => { const p=document.querySelector('.pt-card.is-open .pt-full'); const r=p.getBoundingClientRect(); return {len:p.textContent.length, left:Math.round(r.left), right:Math.round(r.right), scrollWidth:p.scrollWidth, clientWidth:p.clientWidth, whiteSpace:getComputedStyle(p).whiteSpace}; })())`);
    assert(mPre.len > 5000 && mPre.whiteSpace === 'pre-wrap', 'mobile full text is shown with pre-wrap');
    assert(mPre.right <= 391 && mPre.scrollWidth <= mPre.clientWidth + 1, 'mobile 390: full-text pre fits, wraps, no horizontal scroll: ' + JSON.stringify(mPre));
    await screenshot('09_mobile_390_full_text');

    await ev("document.querySelector('.pt-card [data-pt-action=\"copy\"]').scrollIntoView({block:'center'})");
    await click('[data-pt-action="copy"][data-pt-id="risk_v31_default"]', 'mobile copy v31');
    await waitFor("state.ptBusy === false && state.ptTemplates.length === 8 && !$('ptEditor').hidden", 10000, 'mobile copy created editor');
    await ev("$('ptEditor').scrollIntoView({block:'start'})");
    await sleep(250);
    const mobileEditor = await layoutSnapshot();
    assertNoHorizontalOverflow(mobileEditor, 'mobile 390 editor');
    const mEd = await evJSON(`JSON.stringify((() => { const r=$('ptEditor').getBoundingClientRect(); const t=$('ptText').getBoundingClientRect(); return {left:Math.round(r.left), right:Math.round(r.right), width:Math.round(r.width), name:Math.round($('ptName').getBoundingClientRect().width), taLeft:Math.round(t.left), taRight:Math.round(t.right), taScrollWidth:$('ptText').scrollWidth, taClientWidth:$('ptText').clientWidth}; })())`);
    assert(mEd.left >= 0 && mEd.right <= 391 && mEd.taLeft >= 0 && mEd.taRight <= 391, 'mobile 390: editor + textarea fit within viewport: ' + JSON.stringify(mEd));
    await screenshot('10_mobile_390_copy_editor');

    // 移动端清理：通过页面 fetch 删除副本（保持临时库回到 7 内置）
    const mUser = await ev("JSON.stringify(state.ptTemplates.find(t => !t.builtin))");
    const mUserObj = JSON.parse(mUser);
    const delRes = await ev(`fetch('/api/prompt_templates/' + encodeURIComponent(${JSON.stringify(mUserObj.id)}), {method:'DELETE'}).then(r => r.json()).then(j => JSON.stringify(j))`);
    assert(JSON.parse(delRes).ok === true, 'mobile cleanup: copied user template deleted via API');
    const mobileAfter = await ev("JSON.stringify({userCount: state.ptTemplates.filter(t=>!t.builtin).length})");
    await ev("document.querySelector('#promptTemplates [data-close]').click()");
    await waitFor("$('promptTemplates').open === false", 4000, 'mobile dialog closed');
    const closedSnap = await layoutSnapshot();
    assert(closedSnap.docScrollWidth <= closedSnap.innerWidth + 1, 'mobile 390: after closing dialog, page width still fits');

    // ---------- 9) 汇总断言
    const ptReqs = requests.filter(r => r.url.startsWith('/api/prompt_templates'));
    assert(ptReqs.some(r => r.method === 'GET' && r.url === '/api/prompt_templates?full=1'), 'browser fetched GET /api/prompt_templates?full=1');
    assert(ptReqs.some(r => r.method === 'POST' && r.url === '/api/prompt_templates'), 'browser sent POST /api/prompt_templates');
    assert(ptReqs.some(r => r.method === 'POST' && r.url.endsWith('/copy')), 'browser sent POST /api/prompt_templates/<builtin>/copy');
    assert(ptReqs.some(r => r.method === 'DELETE' && r.url.startsWith('/api/prompt_templates/user_')), 'browser sent DELETE /api/prompt_templates/user_*');
    assert(httpErrors.length === 0, 'no HTTP >= 400 during browser run: ' + JSON.stringify(httpErrors));
    assert(consoleErrors.length === 0, 'no console errors: ' + JSON.stringify(consoleErrors));
    assert(exceptions.length === 0, 'no uncaught JS exceptions: ' + JSON.stringify(exceptions));
    assert(fs.existsSync(path.join(PROJ, 'configs', 'prompt_templates.json.bak')), 'temp config .bak exists (test evidence only; real config untouched)');

    Object.assign(evidence, {
      ok: true,
      list1, full1, copyState,
      afterSave: { ...afterSave, userId: savedId },
      api: { count: apiFull.data.count, builtin_count: apiFull.data.builtin_count, user_count: apiFull.data.user_count, savedLen: savedApi.text.length },
      xss: { ...xss, literalProbe: '<b id="ptXssProbe">不应成为元素</b>' },
      armed, afterDelete,
      mobile: { viewport: MOBILE, list: mobileList, cards: mCards, full: { ...mobileFull, pre: mPre }, editor: { ...mobileEditor, fields: mEd }, closed: closedSnap },
      requests: requests.filter(r => r.url.startsWith('/api/prompt_templates')),
      httpErrors, consoleErrors, exceptions, screenshots, findings,
    });
    fs.writeFileSync(OUT_JSON, JSON.stringify(evidence, null, 2), 'utf8');
    console.log(JSON.stringify({ ok: true, builtin: evidence.list1.cards.length, v31_chars: full1.len, copied: copyState.userId, saved: savedId, apiUserCount: apiFull.data.user_count, httpErrors: httpErrors.length, consoleErrors: consoleErrors.length, exceptions: exceptions.length, screenshots: screenshots.length, out: OUT_JSON }, null, 2));
  } catch (err) {
    Object.assign(evidence, { error: String(err && err.stack || err), httpErrors, consoleErrors, exceptions, screenshots, findings, requests: requests.filter(r => r.url.startsWith('/api/prompt_templates')) });
    fs.writeFileSync(OUT_JSON, JSON.stringify(evidence, null, 2), 'utf8');
    throw err;
  } finally {
    try { if (ws) ws.close(); } catch (e) { /* ignore */ }
    try { if (edgeProc) edgeProc.kill(); } catch (e) { /* ignore */ }
    try { if (serverProc) serverProc.kill(); } catch (e) { /* ignore */ }
  }
}

function state_pt_user_count(resp) { return resp.data.user_count; }

main().catch((err) => {
  console.error('VERIFY FAILED:', err && err.stack || err);
  process.exit(1);
});
