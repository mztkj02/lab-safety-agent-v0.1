// r899 PPT screenshots: repo HEAD ui/app + existing isolated copy data, real Flask + headless Edge CDP.
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import net from 'node:net';

const REPO = 'D:\\XHHinfo\\projects\\lab-safety-agent-v0.1';
const COPY = 'D:\\XHHinfo\\tmp\\gui_human_e2e_r897_20261222124854';
const OUT = path.join(REPO, 'reports', 'fusion', 'qa', 'ppt_shots_r899');
const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const PY = path.join(REPO, '.venv', 'Scripts', 'python.exe');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const log = (...a) => console.log(...a);

const PAGES = [
  ['settings', 'settings_after_fix.png', '模型设置', 2500],
  ['benchmark', 'benchmark.png', '模型评测', 2500],
  ['records', 'records.png', '分析记录', 2200],
  ['events', 'events.png', '事件复核', 2200],
  ['stream', 'stream.png', '监控流', 2800],
  ['report', 'report.png', '分析报告', 2200],
  ['inventory', 'inventory.png', '试剂登记', 2200],
  ['versions', 'versions.png', '策略版本', 2200],
];

function freePort() {
  return new Promise((resolve, reject) => {
    const s = net.createServer();
    s.on('error', reject);
    s.listen(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => resolve(p)); });
  });
}

let ws = null;
let nextId = 0;
const pending = new Map();
const consoleErrors = [];
const pageErrors = [];
let logErrors = 0;

function send(method, params = {}, timeoutMs = 60000) {
  return new Promise((resolve, reject) => {
    const id = ++nextId;
    const timer = setTimeout(() => { pending.delete(id); reject(new Error('CDP timeout: ' + method)); }, timeoutMs);
    pending.set(id, {
      resolve: (m) => {
        clearTimeout(timer);
        m.error ? reject(new Error(method + ': ' + JSON.stringify(m.error))) : resolve(m.result || {});
      },
    });
    try { ws.send(JSON.stringify({ id, method, params })); }
    catch (e) { clearTimeout(timer); pending.delete(id); reject(e); }
  });
}

async function ev(expression) {
  const r = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
  if (r.exceptionDetails) throw new Error('page JS: ' + JSON.stringify(r.exceptionDetails).slice(0, 800));
  return r.result ? r.result.value : undefined;
}

async function waitUntil(fn, timeoutMs, label, intervalMs = 300) {
  const t0 = Date.now();
  let last;
  while (Date.now() - t0 < timeoutMs) {
    try { const v = await fn(); if (v) return v; last = v; }
    catch (e) { last = String((e && e.message) || e); }
    await sleep(intervalMs);
  }
  throw new Error('waitUntil timeout: ' + label + ' last=' + JSON.stringify(last).slice(0, 300));
}

function pngSize(file) {
  const b = fs.readFileSync(file);
  return { width: b.readUInt32BE(16), height: b.readUInt32BE(20), bytes: b.length };
}

function killTree(pid) {
  if (!pid) return;
  try { spawn('taskkill', ['/PID', String(pid), '/T', '/F'], { stdio: 'ignore', windowsHide: true }); } catch { /* ignore */ }
}

let srv = null;
let edge = null;
let tmpProfile = null;
let exitCode = 0;

try {
  const port = await freePort();
  const BASE = 'http://127.0.0.1:' + port;
  const env = { ...process.env };
  const removed = [];
  for (const k of Object.keys(env)) {
    if (/API_?KEY|_TOKEN$|SECRET|PASSWORD|^SAFETY_LLM/i.test(k)) { removed.push(k); delete env[k]; }
  }
  env.PYTHONIOENCODING = 'utf-8';
  env.PYTHONUTF8 = '1';
  log('PORT', port, 'ENV_REMOVED', removed.join(',') || '(none)');

  let serverOut = '';
  srv = spawn(PY, ['-X', 'utf8', path.join(OUT, '_serve_r899.py'), '--port', String(port)], {
    cwd: COPY, env, stdio: ['ignore', 'pipe', 'pipe'], windowsHide: true,
  });
  const appendServer = (d) => { serverOut += d.toString('utf8'); if (serverOut.length > 40000) serverOut = serverOut.slice(-40000); };
  srv.stdout.on('data', appendServer);
  srv.stderr.on('data', appendServer);

  await waitUntil(async () => {
    try { const r = await fetch(BASE + '/'); if (r.status === 200) return true; } catch { /* not up yet */ }
    if (srv.exitCode !== null) throw new Error('flask exited code=' + srv.exitCode + ' log=' + serverOut.slice(-2000));
    return false;
  }, 120000, 'flask http ready', 500);
  log('FLASK_UP', BASE, 'serverOutTail', JSON.stringify(serverOut.slice(-500)));

  const status0 = await (await fetch(BASE + '/api/status')).json();
  const backend = status0.backend || {};
  const statusSummary = {
    mode: backend.mode, source: backend.source, model: backend.model, has_api_key: backend.has_api_key,
  };
  let profiles = [];
  try {
    const pj = await (await fetch(BASE + '/api/profiles')).json();
    profiles = (pj.profiles || []).map((p) => ({ name: p.name, enabled: p.enabled, has_key: p.has_key, tasks: p.tasks }));
  } catch (e) { log('PROFILES_ERR', String(e)); }
  log('STATUS', JSON.stringify(statusSummary), 'PROFILES', JSON.stringify(profiles));

  tmpProfile = fs.mkdtempSync(path.join(os.tmpdir(), 'r899-ppt-shots-'));
  edge = spawn(EDGE, [
    '--headless=new', '--disable-gpu', '--no-sandbox', '--disable-extensions', '--no-first-run',
    '--no-default-browser-check', '--disable-background-networking', '--disable-component-update', '--disable-sync',
    '--mute-audio', '--remote-debugging-port=0', '--user-data-dir=' + tmpProfile, 'about:blank',
  ], { stdio: 'ignore', windowsHide: true });

  let wsPort = 0;
  for (let i = 0; i < 300 && !wsPort; i++) {
    try { wsPort = Number(fs.readFileSync(path.join(tmpProfile, 'DevToolsActivePort'), 'utf8').split(/\r?\n/)[0]); } catch { /* wait */ }
    if (!wsPort) await sleep(150);
  }
  if (!wsPort) throw new Error('DevToolsActivePort not ready');
  let version = null;
  for (let i = 0; i < 100 && !version; i++) {
    try { const r = await fetch('http://127.0.0.1:' + wsPort + '/json/version'); if (r.ok) version = await r.json(); } catch { /* wait */ }
    if (!version) await sleep(150);
  }
  if (!version) throw new Error('CDP endpoint not ready');
  log('BROWSER', version.Browser, 'CDP', wsPort);

  const target = await (await fetch('http://127.0.0.1:' + wsPort + '/json/new?about:blank', { method: 'PUT' })).json();
  ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = () => rej(new Error('CDP websocket error')); });

  ws.onmessage = (event) => {
    let msg;
    try { msg = JSON.parse(event.data); } catch { return; }
    if (msg.id && pending.has(msg.id)) { const p = pending.get(msg.id); pending.delete(msg.id); p.resolve(msg); return; }
    const m = msg.method, p = msg.params || {};
    if (m === 'Runtime.exceptionThrown') {
      const d = p.exceptionDetails || {};
      pageErrors.push(String(d.text || (d.exception && d.exception.description) || '').slice(0, 500));
    } else if (m === 'Runtime.consoleAPICalled' && (p.type === 'error' || p.type === 'assert')) {
      const txt = (p.args || []).map((a) => (a.value !== undefined ? String(a.value) : (a.description || a.type))).join(' ');
      consoleErrors.push(txt.slice(0, 500));
    } else if (m === 'Log.entryAdded' && (p.entry || {}).level === 'error') {
      logErrors++;
    }
  };

  await send('Runtime.enable');
  await send('Page.enable');
  await send('Log.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
  await send('Page.navigate', { url: BASE + '/' });
  await waitUntil(async () => await ev("document.readyState === 'complete' && !!document.getElementById('runBtn') && !!document.getElementById('tab-settings') && !!document.getElementById('panel-settings')"), 60000, 'home ready');
  await sleep(2500);

  const homeInfo = await ev(`(() => ({
    title: document.title, href: location.href, innerWidth: innerWidth, innerHeight: innerHeight,
    pill: (document.getElementById('modePill') || {}).textContent, pillClass: (document.getElementById('modePill') || {}).className,
    pageTitle: (document.getElementById('pageTitle') || {}).textContent,
    ls: Object.keys(localStorage).length, ss: Object.keys(sessionStorage).length
  }))()`);
  log('HOME', JSON.stringify(homeInfo));

  const pages = {};
  for (const [key, file, expected, waitMs] of PAGES) {
    const clicked = await ev(`(() => { const t = document.getElementById('tab-${key}'); if (!t) return false; t.click(); return true; })()`);
    if (!clicked) throw new Error('missing tab-' + key);
    await waitUntil(async () => await ev(`(() => { const t = document.getElementById('tab-${key}'); const p = document.getElementById('panel-${key}'); return !!p && !p.hidden && t.classList.contains('active'); })()`), 20000, `panel-${key} visible`);
    await sleep(waitMs);

    // Benchmark's legacy "current model" is unavailable; pick the real usable R897 profile from its dropdown.
    if (key === 'benchmark') {
      const picked = await ev(`(() => {
        const s = document.getElementById('benchModel'); if (!s) return { ok: false, why: 'no select' };
        const o = [...s.options].find(x => x.textContent.includes('R897 Human E2E CommandCode') && !x.disabled);
        if (!o) return { ok: false, options: [...s.options].map(x => x.textContent) };
        s.value = o.value; s.dispatchEvent(new Event('change', { bubbles: true }));
        return { ok: true, value: o.value, label: o.textContent };
      })()`);
      log('BENCH_PICK', JSON.stringify(picked));
      await sleep(1600);
    }

    const info = await ev(`(() => {
      const p = document.getElementById('panel-${key}');
      const norm = s => (s || '').replace(/\\s+/g, ' ').trim();
      const vis = el => { if (!el || el.hidden) return false; const cs = getComputedStyle(el); if (cs.display === 'none' || cs.visibility === 'hidden') return false; const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
      const heads = [...p.querySelectorAll('h1,h2,h3,h4,[role=heading],.panel-title,.section-title,.card-title')].filter(vis).map(x => norm(x.innerText)).filter(Boolean).slice(0, 12);
      const buttons = [...p.querySelectorAll('button')].filter(vis).map(x => norm(x.innerText || x.getAttribute('aria-label'))).filter(Boolean).slice(0, 20);
      const text = norm(p.innerText);
      return {
        title: document.title, pageTitle: (document.getElementById('pageTitle') || {}).textContent,
        breadcrumb: (document.getElementById('crumbName') || {}).textContent,
        pill: (document.getElementById('modePill') || {}).textContent,
        panelVisible: vis(p), headings: heads, buttons, textLength: text.length, text: text.slice(0, 5000),
        scrollHeight: document.documentElement.scrollHeight, innerHeight: innerHeight, scrollY: scrollY,
        horizontalOverflow: document.documentElement.scrollWidth > innerWidth
      };
    })()`);

    const cap = await send('Page.captureScreenshot', { format: 'png', fromSurface: true, captureBeyondViewport: false });
    const filePath = path.join(OUT, file);
    fs.writeFileSync(filePath, Buffer.from(cap.data, 'base64'));
    const dims = pngSize(filePath);
    pages[key] = { key, file, expectedTitle: expected, ...info, ...dims };
    log('SHOT', key, file, JSON.stringify({ size: [dims.width, dims.height], bytes: dims.bytes, title: info.title, pageTitle: info.pageTitle, pill: info.pill, textLength: info.textLength, headings: info.headings, scrollHeight: info.scrollHeight }));

    // Extra settings evidence: scroll to the profile archive list (pill is captured in the first shot).
    if (key === 'settings') {
      const metrics = await ev(`(() => {
        const y = el => el ? Math.round(el.getBoundingClientRect().top + window.scrollY) : null;
        return { profilesBoxTop: y(document.getElementById('profilesBox')), profilesTitleTop: y(document.getElementById('profilesTitle')), listTop: y(document.getElementById('profilesList')), listHeight: (document.getElementById('profilesList') || {}).offsetHeight || null, scrollHeight: document.documentElement.scrollHeight };
      })()`);
      log('SETTINGS_METRICS', JSON.stringify(metrics));
      await ev("(() => { const t = document.getElementById('profilesTitle'); t.scrollIntoView({ block: 'start' }); window.scrollBy(0, -90); return window.scrollY; })()");
      await sleep(700);
      const cap2 = await send('Page.captureScreenshot', { format: 'png', fromSurface: true, captureBeyondViewport: false });
      const p2 = path.join(OUT, 'settings_profiles.png');
      fs.writeFileSync(p2, Buffer.from(cap2.data, 'base64'));
      const dm2 = pngSize(p2);
      pages.settingsProfiles = { key: 'settingsProfiles', file: 'settings_profiles.png', ...dm2, ...metrics,
        text: await ev("(() => ((document.getElementById('profilesBox') || {}).innerText || '').replace(/\\s+/g, ' ').trim().slice(0, 1500))()") };
      log('EXTRA_SHOT', 'settings_profiles.png', JSON.stringify({ size: [dm2.width, dm2.height], bytes: dm2.bytes, scrollY: await ev('window.scrollY') }));
    }

    // The report tab is empty after a fresh load: open the existing record from 分析记录 first.
    if (key === 'records') {
      const opened = await ev(`(() => { const b = document.querySelector('[data-rec-open]'); if (!b) return false; b.click(); return true; })()`);
      log('CLICK_RECORD_OPEN', opened);
      await waitUntil(async () => await ev("(() => { const t = document.getElementById('reportText'); const r = document.getElementById('resultSummary'); return document.getElementById('tab-result').classList.contains('active') && !!t && t.textContent.trim().length > 200 && !!r && !r.hidden; })()"), 30000, 'record report loaded');
      await sleep(1200);
      log('RECORD_REPORT_LOADED', JSON.stringify(await ev("(() => ({ title: document.title, reportChars: document.getElementById('reportText').textContent.length, reportHead: document.getElementById('reportText').textContent.trim().slice(0,180) }))()")));
    }
  }

  const diag = {
    base: BASE, status: statusSummary, profiles, home: homeInfo, pages,
    consoleErrors: [...new Set(consoleErrors)].slice(0, 30), pageErrors: [...new Set(pageErrors)].slice(0, 30), logErrors,
    sanitizedEnvRemoved: removed, cwd: COPY,
  };
  fs.writeFileSync(path.join(OUT, '_diagnostics.json'), JSON.stringify(diag, null, 2));
  log('DONE diagnostics written');
} catch (e) {
  exitCode = 1;
  log('FATAL', String((e && e.stack) || e));
} finally {
  try { ws && ws.close(); } catch { /* ignore */ }
  killTree(edge && edge.pid);
  killTree(srv && srv.pid);
  await sleep(500);
  if (tmpProfile) { try { fs.rmSync(tmpProfile, { recursive: true, force: true }); } catch { /* ignore */ } }
}
process.exit(exitCode);
