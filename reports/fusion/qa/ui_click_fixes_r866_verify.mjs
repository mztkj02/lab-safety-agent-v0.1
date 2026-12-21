// r866 真实浏览器验证（Edge headless + CDP）：r860 P1/P2/P3 修复
// 前置：先跑 ui_click_fixes_r866_build_temp.ps1（隔离副本 + mock 服务在 8137）。
// 用法：node reports/fusion/qa/ui_click_fixes_r866_verify.mjs
// 只写 reports/fusion/qa/ui_click_fixes_r866_shots/、UI_CLICK_FIXES_r866.json 与临时下载目录。
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';

const ROOT = 'D:\\XHHinfo\\projects\\lab-safety-agent-v0.1';
const QA_DIR = path.join(ROOT, 'reports', 'fusion', 'qa');
const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const BASE = 'http://127.0.0.1:8137';
const TMP = 'D:\\XHHinfo\\tmp\\r866_ui_click_fix';
const DL_DIR = path.join(TMP, 'downloads');
const SHOT_DIR = path.join(QA_DIR, 'ui_click_fixes_r866_shots');
const OUT_JSON = path.join(QA_DIR, 'UI_CLICK_FIXES_r866.json');
const VIEWPORT = { width: 1440, height: 900 };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function freePort() {
  return new Promise((res, rej) => {
    const s = net.createServer();
    s.listen(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => res(p)); });
    s.on('error', rej);
  });
}

let nextPrompt = 'r866-verify';
const dialogs = [];
const requests = [];
const httpErrors = [];
const consoleErrors = [];
const exceptions = [];
const downloads = [];
const screenshots = [];
const findings = [];
let ws = null, nextId = 0;
const pending = new Map();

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
  } else if (m.method === 'Page.javascriptDialogOpening') {
    const rec = { type: p.type, message: String(p.message || ''), defaultPrompt: p.defaultPrompt || '', answer: p.type === 'prompt' ? nextPrompt : null };
    dialogs.push(rec);
    send('Page.handleJavaScriptDialog', { accept: true, promptText: p.type === 'prompt' ? (nextPrompt || 'r866-verify') : '' }).catch(() => {});
  } else if (m.method === 'Browser.downloadWillBegin') {
    downloads.push({ guid: p.guid, suggestedFilename: p.suggestedFilename || '', state: 'started' });
  } else if (m.method === 'Browser.downloadProgress') {
    const d = downloads.find((x) => x.guid === p.guid);
    if (d) d.state = p.state || d.state;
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
      disabled: !!el.disabled, text: (el.innerText||'').trim().slice(0,160),
      covered: !(top===el || el.contains(top) || (top && top.contains(el))), topTag: top ? top.tagName+'#'+top.id : ''});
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
  findings.push({ click: label, rect: { x: r.x, y: r.y } });
  return r;
}
async function screenshot(name) {
  await sleep(250);
  const r = await send('Page.captureScreenshot', { format: 'png' });
  const file = path.join(SHOT_DIR, name + '.png');
  fs.writeFileSync(file, Buffer.from(r.data, 'base64'));
  screenshots.push({ name, file, bytes: fs.statSync(file).size });
}
async function apiJson(url) {
  return evJSON(`fetch(${JSON.stringify(url)}).then(r=>r.json()).then(j=>JSON.stringify(j))`);
}
function assert(cond, msg) {
  if (!cond) throw new Error('ASSERT: ' + msg);
  findings.push({ assert: msg, ok: true });
}

async function main() {
  fs.mkdirSync(SHOT_DIR, { recursive: true });
  fs.rmSync(DL_DIR, { recursive: true, force: true });
  fs.mkdirSync(DL_DIR, { recursive: true });
  const cdpPort = await freePort();
  const userDir = fs.mkdtempSync(path.join(os.tmpdir(), 'r866-edge-'));
  const proc = spawn(EDGE, [
    '--headless=new', '--disable-gpu', '--no-sandbox', '--disable-extensions',
    '--no-first-run', '--no-default-browser-check', '--disable-background-networking',
    '--disable-component-update', '--disable-sync', '--mute-audio',
    '--window-size=' + VIEWPORT.width + ',' + VIEWPORT.height,
    '--remote-debugging-port=' + cdpPort, '--user-data-dir=' + userDir, 'about:blank',
  ], { stdio: 'ignore' });
  try {
    let version = null;
    for (let i = 0; i < 100; i++) {
      try { const r = await fetch('http://127.0.0.1:' + cdpPort + '/json/version'); if (r.ok) { version = await r.json(); break; } } catch (e) { /* retry */ }
      await sleep(200);
    }
    if (!version) throw new Error('CDP endpoint not ready');
    const tab = await (await fetch('http://127.0.0.1:' + cdpPort + '/json/new?about:blank', { method: 'PUT' })).json();
    ws = new WebSocket(tab.webSocketDebuggerUrl);
    await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
    ws.onmessage = (e) => onMessage(JSON.parse(e.data));
    await send('Page.enable'); await send('Runtime.enable'); await send('Log.enable'); await send('Network.enable');
    await send('Emulation.setDeviceMetricsOverride', { width: VIEWPORT.width, height: VIEWPORT.height, deviceScaleFactor: 1, mobile: false });
    await send('Browser.setDownloadBehavior', { behavior: 'allow', downloadPath: DL_DIR, eventsEnabled: true });
    await send('Page.navigate', { url: BASE + '/?latest=1' });

    await waitFor("typeof state!=='undefined' && state.live===true && !!state.report && state.report.report_id", 25000, 'page live+latest report');
    const boot = await evJSON(`JSON.stringify({
      live: state.live, sample: state.report.sample_id, report_id: state.report.report_id,
      current: state.currentVersion, page: document.body.dataset.page || '',
      verdict: (document.querySelector('#resultBanner')||{}).innerText || '',
    })`);
    const reportId = boot.report_id;
    const sampleId = boot.sample;
    assert(boot.current === 'v0.9-rules-fast', 'boot current strategy is v0.9-rules-fast');
    assert(boot.report_id.includes(sampleId), 'boot latest report_id contains sample_id (' + reportId + ')');

    // ---------------- P1: feedback -> draft -> no promote button, hint + withdraw only
    await click('#tab-feedback', 'tab-feedback');
    await waitFor("document.body.dataset.page === 'feedback'", 5000, 'feedback page');
    await waitFor("(() => { const s=document.querySelector('#fbOriginal'); return s && s.options.length > 0 && s.value; })()", 6000, 'fbOriginal options');
    await click('#fbNote', 'feedback note');
    await ev("(() => { const t=document.querySelector('#fbNote'); t.value=''; t.focus(); return true; })()");
    await send('Input.insertText', { text: 'r866 浏览器验证：台面整洁，实际无试剂管理风险' });
    nextPrompt = 'r866-verify';
    await click('#fbBtn', 'submit feedback');
    const card = await waitFor(`(() => { const el=document.querySelector('#fbResult .risk'); return el ? JSON.stringify({version:(el.querySelector('.badge')||{}).innerText||'', text:el.innerText}) : ''; })()`, 20000, 'feedback draft card');
    const cardObj = JSON.parse(card);
    const v1 = cardObj.version.trim();
    assert(/^v\d+\.\d+$/.test(v1), 'feedback generated a draft version: ' + v1);
    const p1 = await evJSON(`JSON.stringify({
      promoteInlineExists: !!document.querySelector('#promoteInline'),
      gateHint: (document.querySelector('#promoteGateHint')||{}).innerText || '',
      withdrawExists: !!document.querySelector('#withdrawInline'),
      withdrawText: (document.querySelector('#withdrawInline')||{}).innerText || '',
      cardText: (document.querySelector('#fbResult')||{}).innerText || '',
    })`);
    assert(p1.promoteInlineExists === false, 'P1: #promoteInline is NOT rendered for an ungated feedback draft');
    assert(p1.gateHint.includes('该草案需先通过开发集统计闸门（accepted=true）才能晋升；当前仅可撤回/查看'), 'P1: explicit gate hint shown: ' + p1.gateHint);
    assert(p1.withdrawExists === true && p1.withdrawText.includes('撤回草案'), 'P1: withdraw button offered when can_withdraw=true');
    const ver1 = await apiJson('/api/versions');
    const m1 = ver1.details.find((d) => d.version === v1);
    assert(!!m1 && m1.can_promote === false && m1.can_withdraw === true && m1.gate_accepted === null, 'P1: backend meta v1 can_promote=false, can_withdraw=true, gate_accepted=null');
    assert(ver1.current === 'v0.9-rules-fast', 'P1: current strategy unchanged after feedback');
    assert(requests.filter((r) => r.url.startsWith('/api/promote')).length === 0, 'P1: no POST /api/promote was sent by the UI');
    await ev("document.querySelector('#fbResult').scrollIntoView({block:'center'})");
    await screenshot('01_feedback_card_no_promote_hint_withdraw');

    // ---------------- P1+P2: withdraw the inline draft via its button (same path as versions page)
    nextPrompt = 'r866-verify';
    const dialogsBefore = dialogs.length;
    await click('#withdrawInline', 'withdrawInline');
    await waitFor("(() => { const el=document.querySelector('#withdrawDone'); return el ? el.innerText : ''; })()", 15000, 'inline withdraw done');
    const inlineDone = await evJSON(`JSON.stringify({
      done: (document.querySelector('#withdrawDone')||{}).innerText || '',
      cardText: (document.querySelector('#fbResult')||{}).innerText || '',
      after: state.versionDetails.find(d => d.version === ${JSON.stringify(v1)}) || null,
    })`);
    assert(inlineDone.cardText.includes('已撤回'), 'P2: feedback card shows 已撤回 after inline withdraw');
    assert(inlineDone.after && inlineDone.after.withdrawn === true && inlineDone.after.can_withdraw === false, 'P2: v1 meta is withdrawn=true, can_withdraw=false after withdraw');
    const wd1 = dialogs.slice(dialogsBefore).find((d) => d.type === 'alert');
    assert(!!wd1 && wd1.message.includes('已撤回草案 ' + v1), 'P2: withdraw success alert shown');
    assert(ver1.current === 'v0.9-rules-fast', 'P2: current strategy unchanged (still v0.9-rules-fast)');
    await screenshot('02_feedback_card_after_withdraw');

    // ---------------- P2: versions page -> second feedback draft -> 撤回草案 button from list
    await click('#tab-feedback', 'tab-feedback again');
    await ev("(() => { const t=document.querySelector('#fbNote'); t.value='r866 浏览器验证：第二个草案，用于版本页撤回按钮'; t.dispatchEvent(new Event('input',{bubbles:true})); return t.value; })()");
    nextPrompt = 'r866-verify';
    await click('#fbBtn', 'submit second feedback');
    const card2 = await waitFor(`(() => { const el=document.querySelector('#fbResult .risk'); const b=el && el.querySelector('.badge'); return b && b.innerText.trim() !== ${JSON.stringify(v1)} ? b.innerText.trim() : ''; })()`, 20000, 'second feedback draft card');
    const v2 = String(card2).trim();
    assert(/^v\d+\.\d+$/.test(v2) && v2 !== v1, 'second feedback created another draft: ' + v2);
    await click('#tab-versions', 'tab-versions');
    await waitFor("document.body.dataset.page === 'versions' && !!state.versionDetails.find(d => d.version === " + JSON.stringify(v2) + ")", 12000, 'versions page with v2 details');
    await waitFor("!!document.querySelector('[data-withdraw=" + JSON.stringify(v2) + "]')", 8000, 'v2 withdraw button');
    const versionsBefore = await evJSON(`JSON.stringify({
      rows: Array.from(document.querySelectorAll('#versions .ver')).map((r,i)=>({version:(r.querySelector('span')||{}).innerText||'', text:r.innerText, buttons:Array.from(r.querySelectorAll('button')).map(b=>({text:b.innerText.trim(), dw:b.dataset.withdraw||'', dp:b.dataset.promote||'', dr:b.dataset.rollback||''}))})),
      meta: state.versionDetails.map(d=>({version:d.version,status:d.status,can_promote:d.can_promote,can_rollback:d.can_rollback,can_withdraw:d.can_withdraw,withdrawn:!!d.withdrawn,gate_accepted:d.gate_accepted})),
    })`);
    const rowV2 = versionsBefore.rows.find((r) => r.text.includes(v2));
    const rowV1 = versionsBefore.rows.find((r) => r.text.includes(v1));
    assert(!!rowV2 && rowV2.buttons.some((b) => b.text.includes('撤回草案') && b.dw === v2), 'P2: versions page renders 撤回草案 button for can_withdraw draft ' + v2);
    assert(rowV2.text.includes('不可晋升（未过闸门）'), 'P2: can_promote=false state shown for v2 on versions page');
    assert(!!rowV1 && rowV1.text.includes('已撤回') && rowV1.buttons.length === 0, 'P2: withdrawn v1 row shows 已撤回 and no action buttons');
    await ev("(() => { const el=document.querySelector('[data-withdraw=" + JSON.stringify(v2) + "]'); if (el) el.scrollIntoView({block:'center'}); return true; })()");
    await screenshot('03_versions_page_withdraw_button_for_v2');

    nextPrompt = 'r866-verify';
    const dialogsBefore2 = dialogs.length;
    await click('[data-withdraw="' + v2 + '"]', 'versions 撤回草案 ' + v2);
    await waitFor("(() => { const d=state.versionDetails.find(x=>x.version===" + JSON.stringify(v2) + "); return d && d.withdrawn === true && !document.querySelector('[data-withdraw=" + JSON.stringify(v2) + "]'); })()", 15000, 'v2 withdrawn via versions page');
    const afterV2 = await evJSON(`JSON.stringify({
      row: Array.from(document.querySelectorAll('#versions .ver')).find(r=>r.innerText.includes(${JSON.stringify(v2)}))?.innerText || '',
      meta: state.versionDetails.find(d=>d.version===${JSON.stringify(v2)}),
      current: state.currentVersion,
    })`);
    assert(afterV2.row.includes('已撤回') && !afterV2.row.includes('撤回草案'), 'P2: v2 row becomes 已撤回 with no withdraw button');
    assert(afterV2.meta.withdrawn === true && afterV2.meta.can_withdraw === false && afterV2.meta.can_promote === false, 'P2: v2 meta withdrawn=true after withdraw');
    const wd2 = dialogs.slice(dialogsBefore2).find((d) => d.type === 'alert');
    assert(!!wd2 && wd2.message.includes('已撤回草案 ' + v2), 'P2: withdraw success alert shown for v2');
    const versionsAfter = await apiJson('/api/versions');
    assert(versionsAfter.current === 'v0.9-rules-fast', 'P2: current unchanged after both withdrawals');
    assert(versionsAfter.details.filter((d) => [v1, v2].includes(d.version)).every((d) => d.status === 'withdrawn' && d.can_withdraw === false && d.can_promote === false), 'P2: /api/versions confirms both drafts withdrawn/not promotable');
    await ev("(() => { const r=Array.from(document.querySelectorAll('#versions .ver')).find(x=>x.innerText.includes(" + JSON.stringify(v2) + ")); if (r) r.scrollIntoView({block:'center'}); return true; })()");
    await screenshot('04_versions_page_after_v2_withdrawn');

    // ---------------- P3: report downloads use a de-duplicated filename
    await click('#tab-report', 'tab-report');
    await waitFor("document.body.dataset.page === 'report'", 5000, 'report page');
    await click('#dlMd', 'download md');
    for (let i = 0; i < 100 && !(downloads.length >= 1 && downloads[0].state === 'completed'); i++) await sleep(120);
    await click('#dlJson', 'download json');
    for (let i = 0; i < 100 && !(downloads.length >= 2 && downloads[1].state === 'completed'); i++) await sleep(120);
    await sleep(300);
    const dlFiles = fs.readdirSync(DL_DIR).map((f) => ({ name: f, bytes: fs.statSync(path.join(DL_DIR, f)).size }));
    assert(downloads.length === 2, 'P3: 2 downloads captured (md + json), got ' + downloads.length);
    const mdName = downloads[0].suggestedFilename, jsonName = downloads[1].suggestedFilename;
    assert(mdName === reportId + '_report.md', 'P3: md filename = reportId_report.md (' + mdName + ')');
    assert(jsonName === reportId + '_report.json', 'P3: json filename = reportId_report.json (' + jsonName + ')');
    assert(!mdName.includes(sampleId + '_' + sampleId) && !jsonName.includes(sampleId + '_' + sampleId), 'P3: filename no longer duplicates sample_id');
    assert(dlFiles.some((f) => f.name === mdName && f.bytes > 0) && dlFiles.some((f) => f.name === jsonName && f.bytes > 0), 'P3: both downloaded files exist non-empty: ' + JSON.stringify(dlFiles));
    await screenshot('05_report_downloads_after');

    const postChecks = await evJSON(`JSON.stringify({
      current: state.currentVersion,
      promoteInline: !!document.querySelector('#promoteInline'),
      versionsWithWithdrawBtn: Array.from(document.querySelectorAll('[data-withdraw]')).map(b=>b.dataset.withdraw),
    })`);

    const evidence = {
      ok: true,
      at: new Date().toISOString(),
      browser: version.Browser, engine: version['User-Agent'],
      base: BASE, edge: 'headless CDP',
      boot, reportId, sampleId,
      drafts: { v1, v2 },
      p1: { afterFeedback: p1, meta_v1_after_feedback: m1, promoteRequests: requests.filter((r) => r.url.startsWith('/api/promote')).length },
      p2: { inlineAfterWithdraw: inlineDone, versionsBefore, afterV2, versionsAfterMeta: versionsAfter.details.filter((d) => [v1, v2].includes(d.version)) },
      p3: { downloads, dlFiles, mdName, jsonName },
      postChecks,
      dialogs, httpErrors, consoleErrors, exceptions, screenshots,
      requests: requests.map((r) => r.method + ' ' + r.url + (r.status ? '' : '')),
      findings,
    };
    fs.writeFileSync(OUT_JSON, JSON.stringify(evidence, null, 2), 'utf-8');
    console.log(JSON.stringify({ ok: true, v1, v2, mdName, jsonName, dialogs: dialogs.length, httpErrors: httpErrors.length, consoleErrors: consoleErrors.length, exceptions: exceptions.length, screenshots: screenshots.length, out: OUT_JSON }, null, 2));
  } finally {
    try { if (ws) ws.close(); } catch (e) { /* ignore */ }
    try { proc.kill(); } catch (e) { /* ignore */ }
  }
}

main().catch((err) => {
  console.error('VERIFY FAILED:', err && err.stack || err);
  try {
    fs.writeFileSync(OUT_JSON, JSON.stringify({ ok: false, error: String(err && err.message || err), dialogs, httpErrors, consoleErrors, exceptions, downloads, screenshots, requests, findings }, null, 2), 'utf-8');
  } catch (e) { /* ignore */ }
  process.exit(1);
});
