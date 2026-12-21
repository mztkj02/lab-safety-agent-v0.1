// r880: real headless Edge (CDP) against a DISPOSABLE temp-copy server only.
// Verifies r799 low-label fixes + r855 EA-03/EA-04 with real clicks and real
// POSTs that reach only the temp Flask app started by gui_verify_r880.py.
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const base = process.env.EA_GUI_BASE;
const outDir = process.env.EA_GUI_OUT;
const cdpPort = Number(process.env.EA_GUI_CDP_PORT);
const prefix = process.env.EA_GUI_PREFIX || 'gui_verify_r880';
const jsonFile = process.env.EA_GUI_JSON || path.join(outDir, prefix + '.json');
const edge = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
if (!base || !outDir || !Number.isInteger(cdpPort)) throw new Error('missing EA_GUI_* env');
const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'labscope-r880-gui-'));
const sleep = ms => new Promise(r => setTimeout(r, ms));
const out = {
  startedAt: new Date().toISOString(), base, edge, screenshots: [], errors: [],
  console: [], requests: [], responses: [], checks: {}, note: 'temp-copy Flask server; never the live 8001 service',
};
let proc, ws;

async function main() {
  proc = spawn(edge, [
    '--headless=new', '--disable-gpu', '--no-sandbox', '--disable-extensions',
    '--no-first-run', '--no-default-browser-check', '--disable-background-networking',
    `--remote-debugging-port=${cdpPort}`, `--user-data-dir=${profile}`, 'about:blank',
  ], { stdio: 'ignore' });

  let ver = null;
  for (let i = 0; i < 80; i++) {
    try { const r = await fetch(`http://127.0.0.1:${cdpPort}/json/version`); if (r.ok) { ver = await r.json(); break; } } catch {}
    await sleep(250);
  }
  if (!ver) throw new Error('CDP endpoint not ready');
  out.engine = { browser: ver.Browser, protocolVersion: ver['Protocol-Version'], userAgent: ver['User-Agent'] };

  const tab = await (await fetch(`http://127.0.0.1:${cdpPort}/json/new?about:blank`, { method: 'PUT' })).json();
  ws = new WebSocket(tab.webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
  let nextId = 0; const pending = new Map(); const reqMethods = new Map();
  ws.onmessage = ev => {
    const m = JSON.parse(ev.data);
    if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); return; }
    if (m.method === 'Runtime.exceptionThrown') {
      const d = m.params.exceptionDetails || {};
      out.console.push({ kind: 'exception', text: String(d.exception?.description || d.text || '').slice(0, 800) });
    } else if (m.method === 'Runtime.consoleAPICalled') {
      const text = (m.params.args || []).map(a => a.value !== undefined ? String(a.value) : (a.description || a.type)).join(' ');
      if (!/favicon/i.test(text)) out.console.push({ kind: 'console.' + m.params.type, text: text.slice(0, 500) });
    } else if (m.method === 'Network.requestWillBeSent') {
      const r = m.params.request || {};
      reqMethods.set(m.params.requestId, r.method);
      if (/\/api\//.test(r.url || '')) out.requests.push({
        method: r.method, url: r.url, path: r.url.replace(base.replace(/\/$/, ''), ''),
        postData: r.postData ? String(r.postData).slice(0, 200) : undefined,
      });
    } else if (m.method === 'Network.responseReceived') {
      const r = m.params.response || {};
      if (/\/api\//.test(r.url || '')) out.responses.push({
        status: r.status, method: reqMethods.get(m.params.requestId) || null,
        path: r.url.replace(base.replace(/\/$/, ''), ''),
      });
    } else if (m.method === 'Network.loadingFailed') {
      if (!/favicon/i.test(m.params.errorText || '')) out.errors.push({ kind: 'requestFailed', text: m.params.errorText, type: m.params.type });
    }
  };
  const send = (method, params = {}) => new Promise((resolve, reject) => {
    const i = ++nextId;
    const timer = setTimeout(() => { pending.delete(i); reject(new Error('CDP timeout: ' + method)); }, 30000);
    pending.set(i, m => { clearTimeout(timer); if (m.error) reject(new Error(method + ': ' + JSON.stringify(m.error))); else resolve(m); });
    ws.send(JSON.stringify({ id: i, method, params }));
  });
  const ev = async (expression) => {
    const r = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
    if (r.result?.exceptionDetails) throw new Error('JS: ' + JSON.stringify(r.result.exceptionDetails).slice(0, 800));
    return r.result?.result?.value;
  };
  async function shot(name, fullPage = false) {
    const params = { format: 'png', fromSurface: true, captureBeyondViewport: !!fullPage };
    if (fullPage) {
      const lm = await send('Page.getLayoutMetrics');
      const w = Math.ceil(lm.result.cssContentSize.width), h = Math.ceil(lm.result.cssContentSize.height);
      params.clip = { x: 0, y: 0, width: w, height: h, scale: 1 };
    }
    const r = await send('Page.captureScreenshot', params);
    if (!r.result?.data) throw new Error('captureScreenshot failed: ' + name);
    const file = path.join(outDir, name);
    fs.writeFileSync(file, Buffer.from(r.result.data, 'base64'));
    const b = fs.readFileSync(file);
    const info = { name, file, fullPage, width: b.readUInt32BE(16), height: b.readUInt32BE(20), bytes: b.length };
    out.screenshots.push(info);
    return info;
  }
  async function clickAt(x, y) {
    await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x, y });
    await send('Input.dispatchMouseEvent', { type: 'mousePressed', x, y, button: 'left', clickCount: 1 });
    await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x, y, button: 'left', clickCount: 1 });
    await sleep(180);
  }
  async function clickSel(sel) {
    const p = await ev(`(()=>{const e=document.querySelector(${JSON.stringify(sel)}); if(!e) return null; e.scrollIntoView({block:'center',inline:'center'}); const r=e.getBoundingClientRect(); return {x:r.x+r.width/2,y:r.y+r.height/2,w:r.width,h:r.height,text:(e.innerText||e.getAttribute('aria-label')||'').trim().slice(0,40)};})()`);
    if (!p) throw new Error('element not found for click: ' + sel);
    if (p.w < 1 || p.h < 1) throw new Error('element has no clickable box: ' + sel + ' ' + JSON.stringify(p));
    await sleep(150);
    const p2 = await ev(`(()=>{const e=document.querySelector(${JSON.stringify(sel)}); const r=e.getBoundingClientRect(); return {x:r.x+r.width/2,y:r.y+r.height/2};})()`);
    await clickAt(p2.x, p2.y);
    return { ...p, clickX: Math.round(p2.x), clickY: Math.round(p2.y) };
  }
  async function waitFor(expr, timeout = 15000, label = '') {
    const t0 = Date.now();
    while (Date.now() - t0 < timeout) {
      try { if (await ev(expr)) return true; } catch {}
      await sleep(200);
    }
    throw new Error('waitFor timeout ' + (label || expr.slice(0, 120)));
  }
  const liveWait = `(typeof state !== 'undefined' && state.live === true && document.readyState === 'complete' && Array.isArray(state.versions) && state.versions.length >= 14)`;
  const versionsLoaded = `(Array.isArray(state.versionDetails) && state.versionDetails.length >= 14 && document.querySelectorAll('#versions .ver').length >= 14)`;
  const cardsExpr = `(() => {
    const cards=[...document.querySelectorAll('#versions .ver')].map(card=>{
      const top=card.querySelector(':scope > span');
      const badges=top?[...top.querySelectorAll('.badge')].map(b=>b.innerText.trim()):[];
      const hints=top?[...top.querySelectorAll('.hint')].map(b=>b.innerText.trim()):[];
      const buttons=[...card.querySelectorAll('button')].map(b=>{const r=b.getBoundingClientRect();return {text:b.innerText.trim(),promote:b.dataset.promote||null,rollback:b.dataset.rollback||null,withdraw:b.dataset.withdraw||null,disabled:b.disabled,w:Math.round(r.width),h:Math.round(r.height),top:Math.round(r.top)};});
      const r=card.getBoundingClientRect();
      return {version:(top?top.innerText.trim().split(/\\s+/)[0]:''),text:card.innerText.replace(/\\s+/g,' ').trim(),badges,hints,buttons,rect:{x:Math.round(r.x),y:Math.round(r.y),w:Math.round(r.width),h:Math.round(r.height)}};
    });
    const p=document.getElementById('panel-versions');
    return {count:cards.length,cards,panelHidden:p.hidden,docSW:document.documentElement.scrollWidth,innerW:innerWidth,
      stateCurrent:state.currentVersion,detailsCount:(state.versionDetails||[]).length,
      versionPill:(document.getElementById('versionPill')||{}).innerText||''};
  })()`;
  const dialogsExpr = `({prompts:(window.__promptCalls||[]).slice(),alerts:(window.__alerts||[]).slice()})`;
  const apiPosts = () => out.requests.filter(r => r.method === 'POST').map(r => ({path: r.path, postData: r.postData}));
  const apiPostResponses = () => out.responses.filter(r => r.method === 'POST' || r.method !== 'GET').map(r => ({status: r.status, path: r.path, method: r.method}));

  await send('Page.enable'); await send('Runtime.enable'); await send('Network.enable');
  // ================================================================ DESKTOP 1440x1000
  await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 1000, deviceScaleFactor: 1, mobile: false });
  await send('Page.navigate', { url: base });
  await waitFor(liveWait, 25000, 'desktop boot live');
  await sleep(700);
  out.checks.firstLoad = await ev(`({live:state.live,currentVersion:state.currentVersion,versionsCount:(state.versions||[]).length,versionDetailsCount:(state.versionDetails||[]).length,docSW:document.documentElement.scrollWidth,innerW:innerWidth,pageTitle:document.title,versionPill:(document.getElementById('versionPill')||{}).innerText||''})`);
  await shot(prefix + '_desktop_1440_firstscreen.png');

  out.checks.versionsTabClick = await clickSel('#tab-versions');
  await waitFor(versionsLoaded, 15000, 'versions details loaded');
  await sleep(350);
  out.checks.beforePromote = await ev(cardsExpr);
  await shot(prefix + '_desktop_1440_versions_before.png');
  await shot(prefix + '_desktop_1440_versions_before_full.png', true);

  // Inject dialog stubs only; fetch remains real and reaches only the temp-copy server.
  await ev(`(() => { window.__promptCalls=[]; window.__alerts=[];
    window.prompt = (msg) => { window.__promptCalls.push(String(msg)); return 'ea-browser-r880'; };
    window.alert = (msg) => { window.__alerts.push(String(msg)); }; return true; })()`);

  // ---- real click: promote v0.8 through the UI (POST /api/promote)
  out.checks.promoteClick = await clickSel('[data-promote="v0.8"]');
  await waitFor(`state.currentVersion === 'v0.8' && state.versionDetails.length === 14 && document.querySelectorAll('#versions .ver').length === 14 && !!document.querySelector('[data-rollback="v0.9-rules-fast"]')`, 15000, 'after promote v0.8: 14 cards + baseline rollback button');
  await sleep(350);
  out.checks.afterPromote = await ev(cardsExpr);
  out.checks.afterPromoteDialogs = await ev(dialogsExpr);
  await shot(prefix + '_desktop_1440_after_promote_v08.png');

  // ---- real click: roll back to the once-missing baseline card (EA-03)
  out.checks.rollbackClick = await clickSel('[data-rollback="v0.9-rules-fast"]');
  await waitFor(`state.currentVersion === 'v0.9-rules-fast' && document.querySelectorAll('#versions .ver').length === 14 && document.querySelector('#versions .ver.cur') && document.querySelector('#versions .ver.cur').innerText.includes('v0.9-rules-fast')`, 15000, 'after rollback baseline');
  await sleep(350);
  out.checks.afterRollback = await ev(cardsExpr);
  out.checks.afterRollbackDialogs = await ev(dialogsExpr);
  await shot(prefix + '_desktop_1440_after_rollback_baseline.png');

  // ---- EA-04 wording through the page's rollback() function -> real fetch to temp server
  await ev(`rollback('v0.9-rules-fast').then(() => true)`);
  await sleep(450);
  out.checks.currentRollbackAgainDialogs = await ev(dialogsExpr);
  out.checks.currentRollbackAgainState = await ev(`({current:state.currentVersion,currentPill:(document.getElementById('versionPill')||{}).innerText||''})`);

  out.checks.postsBeforeSettings = apiPosts();
  out.checks.postResponsesBeforeSettings = apiPostResponses();

  // ---- r799 low item 4: settings preset mapping
  out.checks.settingsClick = await clickSel('#tab-settings');
  await waitFor(`document.getElementById('panel-settings').classList.contains('active')`, 8000, 'settings panel active');
  await sleep(700);
  out.checks.settings = await ev(`(()=>{const p=document.getElementById('setProvider'); const o=p.options[p.selectedIndex]; return {providerSelect:p.value,providerText:o?o.textContent.trim():'',baseUrl:document.getElementById('setBaseUrl').value,model:document.getElementById('setModel').value,overrideEnv:document.getElementById('setOverrideEnv').checked};})()`);
  await shot(prefix + '_desktop_1440_settings.png');
  out.checks.totalRequestCounts = {requests: out.requests.length, responses: out.responses.length, posts: out.requests.filter(r => r.method === 'POST').length};

  // ================================================================ MOBILE 390x844 (regression)
  try {
    await send('Emulation.setDeviceMetricsOverride', { width: 390, height: 844, deviceScaleFactor: 1, mobile: true });
    await send('Page.navigate', { url: base });
    await waitFor(liveWait, 25000, 'mobile boot live');
    await sleep(700);
    out.checks.mobileFirstLoad = await ev(`({live:state.live,currentVersion:state.currentVersion,docSW:document.documentElement.scrollWidth,innerW:innerWidth,bodySW:document.body.scrollWidth})`);
    await shot(prefix + '_mobile_390_firstscreen.png');
    out.checks.mobileNavClick = await clickSel('#navToggle');
    await sleep(450);
    out.checks.mobileDrawer = await ev(`({ariaExpanded:document.getElementById('navToggle').getAttribute('aria-expanded'),navOpen:document.body.classList.contains('nav-open'),shadeHidden:document.getElementById('shade').hidden,activeElement:document.activeElement?.id||''})`);
    out.checks.mobileVersionsClick = await clickSel('#tab-versions');
    await waitFor(versionsLoaded, 15000, 'mobile versions loaded');
    await sleep(400);
    out.checks.mobileVersions = await ev(`(()=>{const cards=[...document.querySelectorAll('#versions .ver')]; const c=cards.find(x=>x.querySelector('[data-rollback]')); return {count:cards.length,docSW:document.documentElement.scrollWidth,innerW:innerWidth,bodySW:document.body.scrollWidth,versionPill:(document.getElementById('versionPill')||{}).innerText||'',sampleButton:c?(()=>{const b=c.querySelector('[data-rollback]'); const r=b.getBoundingClientRect(); return {text:b.innerText.trim(),w:Math.round(r.width),h:Math.round(r.height),dataset:b.dataset.rollback};})():null};})()`);
    await shot(prefix + '_mobile_390_versions.png');
  } catch (e) {
    out.checks.mobileError = String(e && e.stack || e);
  }
}

try {
  await main();
  out.finishedAt = new Date().toISOString();
} catch (e) {
  out.topLevelError = String(e && e.stack || e);
  process.exitCode = 1;
} finally {
  try { if (ws) ws.close(); } catch {}
  try { if (proc) proc.kill(); } catch {}
  await sleep(300);
  try { fs.rmSync(profile, { recursive: true, force: true }); } catch {}
  const file = jsonFile;
  fs.writeFileSync(file, JSON.stringify(out, null, 2));
  const before = out.checks.beforePromote, afterP = out.checks.afterPromote, afterR = out.checks.afterRollback;
  const card = (x, v) => x && x.cards ? x.cards.find(c => c.version === v) : null;
  console.log(JSON.stringify({
    file, topLevelError: out.topLevelError || null, engine: out.engine,
    firstLoad: out.checks.firstLoad,
    beforeCount: before && before.count,
    beforeBadges: before ? Object.fromEntries(before.cards.map(c => [c.version, c.badges.join('|')])) : null,
    baselineBefore: card(before, 'v0.9-rules-fast'),
    afterPromote: {count: afterP && afterP.count,current: afterP && afterP.stateCurrent,baseline: card(afterP, 'v0.9-rules-fast'),dialogs: out.checks.afterPromoteDialogs},
    afterRollback: {count: afterR && afterR.count,current: afterR && afterR.stateCurrent,baseline: card(afterR, 'v0.9-rules-fast'),dialogs: out.checks.afterRollbackDialogs},
    currentRollbackAgainDialogs: out.checks.currentRollbackAgainDialogs,
    settings: out.checks.settings,
    posts: out.checks.postsBeforeSettings, postResponses: out.checks.postResponsesBeforeSettings,
    totalRequestCounts: out.checks.totalRequestCounts,
    mobile: out.checks.mobileVersions || out.checks.mobileError || null,
    screenshots: out.screenshots.map(x => ({name:x.name,w:x.width,h:x.height,bytes:x.bytes})),
    consoleCount: out.console.length, errorsCount: out.errors.length,
  }, null, 2));
}
