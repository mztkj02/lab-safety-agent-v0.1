// REAL_BROWSER_E2E_r896 — 真 Flask 临时副本 + 真 Edge headless (CDP) 点击/上传/渲染
// 运行前：在 D:\XHHinfo\tmp\real_browser_e2e_r896_a 起 `python src/main.py serve --port 8836`（.env 为空 -> mock）
// 用法（bundled node）：node reports/... 本文件所在 scripts/real_browser_e2e_r896.mjs
// 只读目标 UI（不改 app/server.py、ui/index.html）；只写 reports/fusion/qa/REAL_BROWSER_E2E_r896.* 与本目录截图。
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import crypto from 'node:crypto';

const ROOT = 'D:\\XHHinfo\\projects\\lab-safety-agent-v0.1';
const QA = path.join(ROOT, 'reports', 'fusion', 'qa');
const SHOT_DIR = path.join(QA, 'real_browser_e2e_r896_shots');
const OUT_JSON = path.join(QA, 'REAL_BROWSER_E2E_r896.json');
const OUT_RAW = path.join(QA, 'REAL_BROWSER_E2E_r896_raw.txt');
const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const BASE = 'http://127.0.0.1:8836';
const TMP_ROOT = 'D:\\XHHinfo\\tmp\\real_browser_e2e_r896_a';
const UPLOAD = path.join(TMP_ROOT, 'ui', 'examples', 'flammable_01.png');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
fs.mkdirSync(SHOT_DIR, { recursive: true });

const report = {
  started_at: new Date().toISOString(),
  node: process.version,
  base: BASE,
  tmp_root: TMP_ROOT,
  upload_file: UPLOAD,
  upload_sha256: null,
  edge_binary: EDGE,
  browser_version: null,
  pre: {},
  steps: [],
  api: [],
  console_errors: [],
  page_errors: [],
  log_errors: [],
  requests: [],
  screenshots: [],
  checks: [],
  timings: {},
};
const rawLines = [];
function log(...a) {
  const line = a.map((x) => (typeof x === 'string' ? x : JSON.stringify(x))).join(' ');
  rawLines.push(line);
  console.log(line);
}
function check(name, ok, detail) {
  report.checks.push({ name, ok: !!ok, detail: detail === undefined ? null : detail });
  log(ok ? 'PASS' : 'FAIL', name, detail === undefined ? '' : JSON.stringify(detail).slice(0, 500));
  return !!ok;
}

let ws = null, nextId = 0;
const pending = new Map();
function send(method, params = {}) {
  return new Promise((resolve, reject) => {
    const id = ++nextId;
    const timer = setTimeout(() => { pending.delete(id); reject(new Error('CDP timeout: ' + method)); }, 60000);
    pending.set(id, { resolve: (m) => { clearTimeout(timer); m.error ? reject(new Error(method + ': ' + JSON.stringify(m.error))) : resolve(m.result || {}); } });
    ws.send(JSON.stringify({ id, method, params }));
  });
}
async function ev(expression) {
  const r = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
  if (r.exceptionDetails) throw new Error('page JS: ' + JSON.stringify(r.exceptionDetails).slice(0, 800));
  return r.result ? r.result.value : undefined;
}
async function waitFor(expr, timeout = 30000, label = '') {
  const t0 = Date.now();
  let last;
  while (Date.now() - t0 < timeout) {
    try { const v = await ev(expr); if (v) return v; last = v; } catch (e) { last = String(e.message || e); }
    await sleep(200);
  }
  throw new Error('waitFor timeout: ' + (label || expr) + ' last=' + JSON.stringify(last).slice(0, 300));
}
async function shot(name) {
  const r = await send('Page.captureScreenshot', { format: 'png' });
  const file = path.join(SHOT_DIR, name + '.png');
  fs.writeFileSync(file, Buffer.from(r.data, 'base64'));
  report.screenshots.push({ name, file: path.relative(ROOT, file), bytes: fs.statSync(file).size });
  log('SHOT', name, fs.statSync(file).size);
}
async function tabClick(id) {
  await ev(`document.getElementById(${JSON.stringify(id)}).click()`);
  await sleep(300);
}

const CDP_METHODS = ['Page.enable', 'Runtime.enable', 'Network.enable', 'Log.enable'];
const apiRelevant = (u) => /\/api\/(analyze|retention\/(status|preview|run)|backend|settings|cost\/summary)/.test(u);

async function main() {
  report.upload_sha256 = crypto.createHash('sha256').update(fs.readFileSync(UPLOAD)).digest('hex');
  report.started_at = new Date().toISOString();
  log('START', report.started_at, 'upload', UPLOAD, report.upload_sha256.slice(0, 16));
  // Precondition: real HTTP home + API
  const hr = await fetch(BASE + '/');
  report.pre.home_http_status = hr.status;
  report.pre.home_content_type = hr.headers.get('content-type');
  const homeText = await hr.text();
  report.pre.home_has_ui = homeText.includes('id="runBtn"') && homeText.includes('id="retentionPreviewBtn"');
  report.pre.home_bytes = Buffer.byteLength(homeText, 'utf8');
  const rs = await fetch(BASE + '/api/retention/status');
  report.pre.retention_status_http = rs.status;
  try { report.pre.retention_status = await rs.json(); } catch { report.pre.retention_status = null; }
  log('PRECOND', JSON.stringify(report.pre).slice(0, 800));
  check('real_flask_home_200', hr.status === 200 && report.pre.home_has_ui, { status: hr.status, bytes: report.pre.home_bytes });
  check('real_flask_retention_status_200', rs.status === 200 && report.pre.retention_status && report.pre.retention_status.ok === true);
  check('pre_retention_auto_false', !report.pre.retention_status || report.pre.retention_status.retention_auto === false, report.pre.retention_status);

  const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'labscope-e2e-r896-'));
  const proc = spawn(EDGE, [
    '--headless=new', '--disable-gpu', '--no-sandbox', '--disable-extensions', '--no-first-run',
    '--no-default-browser-check', '--disable-background-networking', '--disable-component-update',
    '--disable-sync', '--mute-audio', '--remote-debugging-port=0',
    '--user-data-dir=' + profile, 'about:blank',
  ], { stdio: 'ignore', windowsHide: true });
  try {
    let port = 0;
    for (let i = 0; i < 150 && !port; i++) {
      try { port = Number(fs.readFileSync(path.join(profile, 'DevToolsActivePort'), 'utf8').split(/\r?\n/)[0]); } catch (e) { /* wait */ }
      if (!port) await sleep(150);
    }
    if (!port) throw new Error('DevToolsActivePort not ready');
    let version = null;
    for (let i = 0; i < 80 && !version; i++) {
      try { const r = await fetch(`http://127.0.0.1:${port}/json/version`); if (r.ok) version = await r.json(); } catch (e) { /* wait */ }
      if (!version) await sleep(150);
    }
    if (!version) throw new Error('CDP endpoint not ready');
    report.browser_version = version.Browser;
    log('BROWSER', JSON.stringify(version).slice(0, 400));
    const target = await (await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: 'PUT' })).json();
    ws = new WebSocket(target.webSocketDebuggerUrl);
    await new Promise((res, rej) => { ws.onopen = res; ws.onerror = () => rej(new Error('CDP websocket error')); });
    ws.onmessage = async (event) => {
      let msg; try { msg = JSON.parse(event.data); } catch { return; }
      if (msg.id && pending.has(msg.id)) { const p = pending.get(msg.id); pending.delete(msg.id); p.resolve(msg); return; }
      const m = msg.method, p = msg.params || {};
      try {
        if (m === 'Runtime.exceptionThrown') {
          const d = p.exceptionDetails || {};
          report.page_errors.push({ text: d.text || d.exception?.description || '', url: d.url || '', line: d.lineNumber, column: d.columnNumber, at: Date.now() });
          log('PAGEERROR', JSON.stringify(d).slice(0, 500));
        } else if (m === 'Runtime.consoleAPICalled') {
          if (p.type === 'error' || p.type === 'assert') {
            const txt = (p.args || []).map((a) => a.value !== undefined ? String(a.value) : (a.description || a.type)).join(' ');
            report.console_errors.push({ type: p.type, text: txt.slice(0, 1000), at: Date.now() });
            log('CONSOLE_ERROR', txt.slice(0, 500));
          }
        } else if (m === 'Log.entryAdded') {
          const e = p.entry || {};
          if (e.level === 'error') { report.log_errors.push({ text: e.text || '', source: e.source || '', url: e.url || '', at: Date.now() }); log('LOG_ERROR', JSON.stringify(e).slice(0, 300)); }
        } else if (m === 'Network.requestWillBeSent') {
          if (apiRelevant(p.request?.url || '')) {
            report.requests.push({ requestId: p.requestId, url: p.request.url, method: p.request.method, at: Date.now() });
            log('REQ', p.request.method, p.request.url);
          }
        } else if (m === 'Network.responseReceived') {
          const u = p.response?.url || '';
          if (apiRelevant(u)) {
            let row = report.requests.find((x) => x.requestId === p.requestId);
            if (!row) { row = { requestId: p.requestId, url: u }; report.requests.push(row); }
            row.status = p.response.status;
            row.mime = p.response.mimeType;
            row.resp_at = Date.now();
            log('RESP', p.response.status, p.response.mimeType, u);
            if (/\/api\/(analyze|retention\/preview)/.test(u)) {
              try {
                const body = await send('Network.getResponseBody', { requestId: p.requestId });
                const txt = body.base64Encoded ? Buffer.from(body.body, 'base64').toString('utf8') : body.body;
                row.body_len = txt.length;
                row.body_head = txt.slice(0, 800);
              } catch (e) { row.body_err = String(e.message || e); }
            }
          }
        } else if (m === 'Network.loadingFinished') {
          const row = report.requests.find((x) => x.requestId === p.requestId);
          if (row) row.finished_at = Date.now();
        }
      } catch (e) { log('EVENT_ERROR', m, String(e.message || e)); }
    };
    for (const meth of CDP_METHODS) await send(meth);
    await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
    await send('Page.navigate', { url: BASE + '/' });
    await waitFor(`document.readyState==='complete' && !!document.getElementById('fileInput') && !!document.getElementById('runBtn')`, 30000, 'home ready');
    await sleep(1200);
    report.steps.push({ step: 'navigate_home', ok: true, at: Date.now() });
    await shot('01_home_initial_1440');
    let info = await ev(`(() => {
      const m = document.querySelector('meta[name="viewport"]');
      return { title: document.title, url: location.href, w: innerWidth, h: innerHeight,
        bodyTextHead: (document.body.innerText || '').slice(0, 300),
        hasFileInput: !!document.getElementById('fileInput'), hasRunBtn: !!document.getElementById('runBtn'),
        runDisabled: document.getElementById('runBtn').disabled,
        sw: document.documentElement.scrollWidth, iw: innerWidth,
        visibleRetPreview: !!(document.getElementById('retentionPreviewBtn') && document.getElementById('retentionPreviewBtn').getClientRects().length) };
    })()`);
    report.home = info;
    log('HOME', JSON.stringify(info).slice(0, 600));
    check('home_has_no_pageerror_after_load', report.page_errors.length === 0, report.page_errors.length);
    check('home_has_no_console_error_after_load', report.console_errors.length === 0, report.console_errors.slice(0, 3));

    // real file upload through CDP DOM.setFileInputFiles
    const doc = await send('DOM.getDocument', { depth: -1, pierce: true });
    const q = await send('DOM.querySelector', { nodeId: doc.root.nodeId, selector: '#fileInput' });
    if (!q.nodeId) throw new Error('fileInput node not found');
    await send('DOM.setFileInputFiles', { nodeId: q.nodeId, files: [UPLOAD] });
    // change handler 会调用 setFile(...) 后把 input.value=''（所以不能再读 input.files[0]）。
    const uploadInfo = await waitFor(`(() => { const f=(typeof state!=='undefined' && state.file) ? state.file : null; if (!f) return null; return {name:f.name,size:f.size,type:f.type,runDisabled:document.getElementById('runBtn').disabled,bodyHasName:document.body.innerText.includes('flammable_01')}; })()`, 20000, 'file selected + run enabled');
    report.upload_after = uploadInfo;
    log('UPLOADED', JSON.stringify(uploadInfo));
    check('real_file_input_uploaded', uploadInfo.name === 'flammable_01.png' && uploadInfo.size === fs.statSync(UPLOAD).size, uploadInfo);
    await sleep(700);
    await shot('02_file_selected_1440');
    report.steps.push({ step: 'upload_file_input', ok: true, file: UPLOAD, at: Date.now() });

    // click the actual run button via DOM click
    const tAnalyze0 = Date.now();
    await ev(`document.getElementById('runBtn').click(); true`);
    report.steps.push({ step: 'click_run', ok: true, at: tAnalyze0 });
    const waitAnalyze = await waitFor(`(() => { const s=document.getElementById('resultSummary'); return (s && !s.hidden && (s.innerText||'').trim().length > 20) ? true : false; })()`, 90000, 'resultSummary visible');
    await sleep(500);
    report.timings.analyze_until_resultSummary_ms = Date.now() - tAnalyze0;
    const resultInfo = await ev(`(() => {
      const s=document.getElementById('resultSummary');
      const body=document.body.innerText;
      const txt=s? s.innerText : '';
      return { summary_len: txt.length, summary_head: txt.slice(0, 700),
        headline: (document.getElementById('resultHeadline')||{}).innerText || '',
        status: (document.getElementById('progress')||{}).innerText || '',
        bodyHasMock: body.includes('模拟结果') || body.includes('模拟模式'),
        bodyHasConclusion: body.includes('本次结论'),
        bodyHasRisk: /高风险|待复核|未识别到明确风险|风险/.test(txt),
        htmlSnippet: s ? s.outerHTML.slice(0, 300) : '' };
    })()`);
    report.analyze_result = resultInfo;
    log('RESULT', JSON.stringify(resultInfo).slice(0, 800));
    check('result_panel_rendered_after_real_http_analyze', resultInfo.summary_len > 20 && resultInfo.bodyHasConclusion, resultInfo);
    const analyzeResp = report.requests.find((r) => /\/api\/analyze(\?|$)/.test(r.url));
    report.analyze_http = analyzeResp || null;
    check('analyze_http_200', !!analyzeResp && analyzeResp.status === 200, analyzeResp && { status: analyzeResp.status, mime: analyzeResp.mime, url: analyzeResp.url });
    check('analyze_via_real_http_saw_response', !!analyzeResp);
    await ev(`document.getElementById('resultSummary').scrollIntoView({block:'start'}); true`);
    await sleep(600);
    await shot('03_result_rendered_1440');
    report.steps.push({ step: 'result_visible', ok: true, at: Date.now(), ms: Date.now() - tAnalyze0 });

    // new feature: retention preview (UI1-02). Open settings tab via click.
    await tabClick('tab-settings');
    const settingsReady = await waitFor(`(() => { const p=document.getElementById('panel-settings'); return p && !p.hidden && document.getElementById('retentionPreviewBtn') ? true : false; })()`, 20000, 'settings panel visible');
    await sleep(900);
    report.retention_ui_before = await ev(`(() => {
      const b=document.getElementById('retentionPreviewBtn'), s=document.getElementById('retentionSummary'), d=b? b.closest('details'):null, c=document.getElementById('prefRetentionAuto');
      return { hasBtn: !!b, btnText: b? b.innerText : '', summaryText: s? s.innerText.slice(0,120) : '', detailsOpen: d? d.open : null,
        prefRetentionAuto: c? c.checked : null };
    })()`);
    if (report.retention_ui_before.detailsOpen === false) {
      await ev(`(() => { const b=document.getElementById('retentionPreviewBtn'); const d=b.closest('details'); if(d) d.open=true; return d?d.open:null; })()`);
    }
    await sleep(300);
    const tRet0 = Date.now();
    await ev(`document.getElementById('retentionPreviewBtn').click(); true`);
    const retChanged = await waitFor(`(() => { const s=document.getElementById('retentionSummary'); const m=document.getElementById('retentionMsg'); const t=s? s.innerText:'', mt=m? m.innerText:''; return (t && t.trim() !== '尚未预览。' && (t.includes('可清理')||t.includes('无')||t.includes('清理')||t.includes('days')||t.includes('candidates')||t.includes('sessions'))) || /预览/.test(mt) ? true : false; })()`, 20000, 'retention preview rendered');
    await sleep(600);
    report.timings.retention_preview_until_text_ms = Date.now() - tRet0;
    report.retention_ui_after = await ev(`(() => {
      const b=document.getElementById('retentionPreviewBtn'), s=document.getElementById('retentionSummary'), m=document.getElementById('retentionMsg'), a=document.getElementById('retentionApplyBtn');
      return { summaryText: s? s.innerText.slice(0, 1500) : '', msg: m? m.innerText : '', applyDisabled: a? a.disabled : null };
    })()`);
    log('RETENTION', JSON.stringify(report.retention_ui_after).slice(0, 900));
    const retResp = report.requests.find((r) => /\/api\/retention\/preview(\?|$)/.test(r.url));
    report.retention_http = retResp || null;
    check('retention_preview_http_200', !!retResp && retResp.status === 200, retResp && { status: retResp.status, url: retResp.url });
    check('retention_preview_rendered_text', retChanged && report.retention_ui_after.summaryText.trim() !== '尚未预览。', report.retention_ui_after.summaryText.slice(0, 200));
    await ev(`document.getElementById('retentionPreviewBtn').scrollIntoView({block:'center'}); true`);
    await sleep(500);
    await shot('04_retention_preview_1440');
    report.steps.push({ step: 'retention_preview', ok: true, at: Date.now() });

    check('zero_page_errors_full_run', report.page_errors.length === 0, report.page_errors.slice(0, 5));
    check('zero_console_errors_full_run', report.console_errors.length === 0, report.console_errors.slice(0, 5));
    check('zero_log_errors_full_run', report.log_errors.length === 0, report.log_errors.slice(0, 5));
    try { await send('Browser.close'); } catch (e) { /* ignore */ }
  } catch (e) {
    report.error = String(e && e.stack || e);
    log('FATAL', report.error.slice(0, 2000));
  } finally {
    try { proc.kill(); } catch (e) { /* ignore */ }
    try { ws && ws.close(); } catch (e) { /* ignore */ }
    report.ended_at = new Date().toISOString();
    report.duration_ms = new Date(report.ended_at).getTime() - new Date(report.started_at).getTime();
    report.summary = {
      checks_total: report.checks.length,
      checks_passed: report.checks.filter((c) => c.ok).length,
      checks_failed: report.checks.filter((c) => !c.ok).length,
      page_errors: report.page_errors.length,
      console_errors: report.console_errors.length,
      log_errors: report.log_errors.length,
      screenshots: report.screenshots.length,
      fatal: report.error || null,
    };
    log('SUMMARY', JSON.stringify(report.summary));
    fs.writeFileSync(OUT_JSON, JSON.stringify(report, null, 2));
    fs.writeFileSync(OUT_RAW, rawLines.join('\n'));
    process.exitCode = report.summary.checks_failed || report.error ? 1 : 0;
  }
}
main();
