// r884 总装接线 · 真浏览器抽验（Edge headless + CDP）
// 前置：两个本地服务已起：
//   8142 = 隔离副本 D:\XHHinfo\tmp\r884_browser\root（SAFETY_LLM_BASE_URL=http://127.0.0.1:9/v1, TIMEOUT=1 → 真 pipeline 失败路径）
//   8141 = 真实仓库（.env glm-4v-flash；已真跑 2 次 risk_044 / camera=e2e_r884_cam → auto_candidate + 2 帧告警候选）
// 用法（bundled node）：<node.exe> reports/fusion/qa/wiring_mainpath_r884_verify.mjs
// 只写 reports/fusion/qa/wiring_mainpath_r884_shots/ 与 WIRING_MAINPATH_r884_browser.json。
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const ROOT = 'D:\\XHHinfo\\projects\\lab-safety-agent-v0.1';
const QA = path.join(ROOT, 'reports', 'fusion', 'qa');
const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const SHOT_DIR = path.join(QA, 'wiring_mainpath_r884_shots');
const OUT_JSON = path.join(QA, 'WIRING_MAINPATH_r884_browser.json');
const FAIL_BASE = 'http://127.0.0.1:8142';
const REAL_BASE = 'http://127.0.0.1:8141';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
fs.mkdirSync(SHOT_DIR, { recursive: true });

const checks = [], shots = [], pageErrors = [], consoleErrors = [];
function check(name, ok, detail) {
  checks.push({ name, ok: !!ok, detail: detail === undefined ? null : detail });
  if (!ok) console.log('FAIL ' + name + ' :: ' + JSON.stringify(detail).slice(0, 500));
  return !!ok;
}

let ws = null, nextId = 0;
const pending = new Map();
function send(method, params = {}) {
  return new Promise((resolve, reject) => {
    const id = ++nextId;
    const timer = setTimeout(() => { pending.delete(id); reject(new Error('CDP timeout: ' + method)); }, 45000);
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
    await sleep(250);
  }
  throw new Error('waitFor timeout: ' + (label || expr) + ' last=' + JSON.stringify(last).slice(0, 300));
}
async function shot(name) {
  const r = await send('Page.captureScreenshot', { format: 'png' });
  const file = path.join(SHOT_DIR, name + '.png');
  fs.writeFileSync(file, Buffer.from(r.data, 'base64'));
  shots.push({ name, file, bytes: fs.statSync(file).size });
}
const TINY_PNG = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==';

async function go(url, readyExpr, timeout = 30000) {
  await send('Page.navigate', { url });
  await waitFor(`document.readyState==='complete' && (${readyExpr})`, timeout, 'ready ' + url);
  await sleep(500);
}

async function openAndClickEvents() {
  await ev(`document.getElementById('tab-events').click()`);
  await sleep(700);
  await waitFor(`document.getElementById('eventList') && document.getElementById('eventList').innerText.length > 0`, 20000, 'events loaded');
}

async function showAllEvents() {
  // 默认「只看待复核队列」；auto_candidate 高置信事件不在队列里，切到全部事件才看得到。
  await ev(`(() => { const cb = document.getElementById('eventQueueOnly'); if (cb.checked) { cb.checked = false; cb.dispatchEvent(new Event('change', { bubbles: true })); } return true; })()`);
  await sleep(900);
}

async function openFirstEventCard(matchText) {
  const clicked = await ev(`(() => {
    const cards = [...document.querySelectorAll('[data-event-open]')];
    const target = cards.find(b => (b.closest('.review-card')?.innerText || '').includes(${JSON.stringify(matchText)})) || cards[0];
    if (!target) return false; target.click(); return true;
  })()`);
  if (!clicked) throw new Error('no event card to click');
  await waitFor(`document.getElementById('eventDetail').style.display === 'block' && document.getElementById('eventDetailBody').innerText.length > 20`, 15000, 'event detail');
  await sleep(400);
}

async function openEventCardByText(...needles) {
  const clicked = await ev(`(() => {
    const cards = [...document.querySelectorAll('.review-card')];
    const card = cards.find(c => ${JSON.stringify(needles)}.every(n => c.innerText.includes(n)));
    if (!card) return false;
    const btn = card.querySelector('[data-event-open]');
    if (!btn) return false; btn.click(); return true;
  })()`);
  if (!clicked) throw new Error('no matching event card: ' + JSON.stringify(needles));
  await waitFor(`document.getElementById('eventDetail').style.display === 'block' && document.getElementById('eventDetailBody').innerText.length > 20`, 15000, 'event detail');
  await sleep(400);
}

async function main() {
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'labscope-r884-'));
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
    const target = await (await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: 'PUT' })).json();
    ws = new WebSocket(target.webSocketDebuggerUrl);
    await new Promise((res, rej) => { ws.onopen = res; ws.onerror = () => rej(new Error('CDP websocket error')); });
    ws.onmessage = (event) => {
      const msg = JSON.parse(event.data);
      if (msg.id && pending.has(msg.id)) { pending.get(msg.id).resolve(msg); pending.delete(msg.id); return; }
      if (msg.method === 'Runtime.exceptionThrown') pageErrors.push(JSON.stringify(msg.params.exceptionDetails).slice(0, 600));
      if (msg.method === 'Runtime.consoleAPICalled' && msg.params.type === 'error') consoleErrors.push(JSON.stringify(msg.params.args).slice(0, 400));
    };
    await send('Page.enable'); await send('Runtime.enable');
    await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });

    // ================= A. 隔离副本（8142）：真实失败路径 → analysis_errors / analysis_failed GUI 可见
    const stFail = await (await fetch(FAIL_BASE + '/api/status')).json();
    check('fail_server_api_unreachable_config', stFail.backend && stFail.backend.mode === 'api' && /127\.0\.0\.1:9/.test(stFail.backend.base_url), stFail.backend && stFail.backend.base_url);
    await go(FAIL_BASE + '/', `!!document.getElementById('runBtn') && document.body.classList.contains('online')`);
    await waitFor(`document.getElementById('serverStatus').innerText.includes('在线')`, 15000, 'online');
    // 注入文件并点「运行分析」（真走 /api/analyze；服务端 env 指向不可达端口 → 模型调用失败）
    const injected = await ev(`(() => {
      const b64 = ${JSON.stringify(TINY_PNG)};
      const bin = atob(b64); const bytes = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
      const file = new File([bytes], 'shot.png', { type: 'image/png' });
      const dt = new DataTransfer(); dt.items.add(file);
      const input = document.getElementById('fileInput');
      input.files = dt.files; input.dispatchEvent(new Event('change', { bubbles: true }));
      return !!(window.state && window.state.file) || true;
    })()`);
    await sleep(600);
    await ev(`document.getElementById('runBtn').click()`);
    await waitFor(`/分析未完成/.test(document.getElementById('resultHeadline').innerText)`, 45000, 'failure headline');
    await sleep(500);
    const failRes = await ev(`JSON.stringify({
      headline: document.getElementById('resultHeadline').innerText,
      flags: document.getElementById('resultFlags').innerText,
      banner: document.getElementById('resultBanner').innerText,
      risks: document.getElementById('risks').innerText,
      tech: document.getElementById('resultTechnicalBody').innerText,
      summaryClass: document.getElementById('resultSummary').className,
      summaryHidden: document.getElementById('resultSummary').hidden,
    })`);
    const F = JSON.parse(failRes);
    check('fail_headline_says_analysis_incomplete', /分析未完成/.test(F.headline) && /不能当作/.test(F.headline), F.headline);
    check('fail_flags_badge', /分析失败/.test(F.flags) && /待复核 1/.test(F.flags), F.flags);
    check('fail_banner_lists_errors_and_next_step', /分析未完成/.test(F.banner) && /不能当作/.test(F.banner) && /怎么办/.test(F.banner) && /模型调用失败/.test(F.banner), F.banner.slice(0, 500));
    check('fail_risk_card_visible', /分析失败（需人工复核）/.test(F.risks) && /分析失败事件/.test(F.risks) && /不是“未发现风险”/.test(F.risks), F.risks.slice(0, 500));
    check('fail_technical_decision_routing', /主链决策/.test(F.tech) && /需人工复核/.test(F.tech) && /调度路由/.test(F.tech) && /已降级|失败/.test(F.tech), F.tech.slice(0, 600));
    check('fail_summary_urgent_visible', /urgent/.test(F.summaryClass) && F.summaryHidden === false, F.summaryClass);
    await shot('failure_result_1440');

    // 事件复核页：analysis_failed 卡在队列里
    await openAndClickEvents();
    const failEvents = await ev(`JSON.stringify({
      head: document.getElementById('eventList').innerText.slice(0, 800),
      summary: document.getElementById('eventSummary').innerText,
      queueOnly: document.getElementById('eventQueueOnly').checked,
    })`);
    const FE = JSON.parse(failEvents);
    check('fail_event_queue_shows_analysis_failed', /分析失败（需人工复核）/.test(FE.head) && /为什么需要复核/.test(FE.head), FE.head.slice(0, 500));
    await shot('failure_events_1440');
    await openFirstEventCard('分析失败');
    const failDetail = await ev(`document.getElementById('eventDetailBody').innerText`);
    check('fail_event_detail_decision_routing', /分析失败/.test(failDetail) && /主链决策/.test(failDetail) && /需人工复核/.test(failDetail) && /调度路由/.test(failDetail), failDetail.slice(0, 700));
    await shot('failure_event_detail_1440');

    // 网关：真实调度候选（当前配置 fake-browser-model 优先，而非 registry needs_key）
    await ev(`openModelRef('gatewaySection')`);
    await waitFor(`document.getElementById('modelRef').open && /当前配置实际调度候选/.test(document.body.innerText)`, 30000, 'gateway dispatch preview');
    await sleep(500);
    const failGw = await ev(`document.getElementById('modelRef').innerText`);
    check('fail_gateway_dispatch_preview_current_model', /当前配置实际调度候选/.test(failGw) && /fake-browser-model/.test(failGw) && /settings_llm/.test(failGw), failGw.slice(failGw.indexOf('真实调度候选'), failGw.indexOf('真实调度候选') + 700));
    await shot('failure_gateway_1440');

    // ================= B. 真实仓库（8141）：真 glm-4v-flash 结果 + 2 帧告警候选 + 事件复核 + 网关
    await go(REAL_BASE + '/?latest=1', `location.port === '8141' && !!document.getElementById('resultSummary') && document.getElementById('resultSummary').hidden === false && document.getElementById('resultHeadline').innerText.length > 0`, 40000);
    await sleep(1200);
    const realRes = await ev(`JSON.stringify({
      headline: document.getElementById('resultHeadline').innerText,
      flags: document.getElementById('resultFlags').innerText,
      banner: document.getElementById('resultBanner').innerText,
      tech: document.getElementById('resultTechnicalBody').innerText,
      risks: document.getElementById('risks').innerText.slice(0, 600),
    })`);
    const R = JSON.parse(realRes);
    check('real_result_headline_has_findings', /发现 \d+ 项/.test(R.headline) && !/未识别到/.test(R.headline) && !/分析未完成/.test(R.headline), R.headline);
    check('real_flag_auto_candidate_not_confirmed', /自动候选（未确认）/.test(R.flags), R.flags);
    check('real_banner_mainpath_auto_candidate', /主链判定：自动候选（未确认）/.test(R.banner) && /自动候选不是已确认结论/.test(R.banner), R.banner.slice(0, 600));
    check('real_banner_alert_candidate_pending_confirmation', /告警候选（待人工确认）/.test(R.banner) && /不自动确认、不发送真实通知/.test(R.banner), R.banner.slice(0, 900));
    check('real_technical_routing_glm', /glm-4v-flash/.test(R.tech) && /主链决策/.test(R.tech) && /调度路由/.test(R.tech) && /settings_llm/.test(R.tech), R.tech.slice(0, 900));
    await shot('real_result_1440');

    await openAndClickEvents();
    const queueOnlyText = await ev(`document.getElementById('eventList').innerText`);
    check('real_auto_candidate_not_in_human_queue', !/risk_044/.test(queueOnlyText), queueOnlyText.slice(0, 200));
    await showAllEvents();
    await waitFor(`[...document.querySelectorAll('.review-card')].some(c => c.innerText.includes('risk_044') && c.innerText.includes('试剂管理异常'))`, 20000, 'risk_044 reagent card');
    await openEventCardByText('risk_044', '试剂管理异常');
    const realDetail = await ev(`document.getElementById('eventDetailBody').innerText`);
    check('real_event_detail_decision_routing', /主链决策/.test(realDetail) && /自动候选（未确认）/.test(realDetail) && /调度路由/.test(realDetail) && /glm-4v-flash/.test(realDetail), realDetail.slice(0, 800));
    await shot('real_event_detail_1440');

    await ev(`openModelRef('gatewaySection')`);
    await waitFor(`document.getElementById('modelRef').open && /当前配置实际调度候选/.test(document.body.innerText)`, 30000, 'real gateway dispatch preview');
    await sleep(500);
    const realGw = await ev(`document.getElementById('modelRef').innerText`);
    check('real_gateway_dispatch_preview_glm_first', /当前配置实际调度候选/.test(realGw) && /glm-4v-flash/.test(realGw) && /settings_llm/.test(realGw) && /首选 settings_llm/.test(realGw), realGw.slice(realGw.indexOf('真实调度候选'), realGw.indexOf('真实调度候选') + 800));
    await shot('real_gateway_1440');

    check('no_page_js_errors', pageErrors.length === 0, pageErrors.slice(0, 3));
    check('no_unexpected_console_errors', consoleErrors.length <= 4, consoleErrors.slice(0, 4));
    fs.writeFileSync(OUT_JSON, JSON.stringify({
      schema: 'wiring-mainpath-r884-browser-v1', at: new Date().toISOString(),
      edge: version.Browser, checks, shots, pageErrors, consoleErrors,
      passed: checks.filter(c => c.ok).length, total: checks.length,
    }, null, 2), 'utf8');
    console.log(`checks ${checks.filter(c => c.ok).length}/${checks.length} passed; shots=${shots.length}; pageErrors=${pageErrors.length}; consoleErrors=${consoleErrors.length}`);
  } finally {
    try { ws && ws.close(); } catch (e) { /* ignore */ }
    try { proc.kill(); } catch (e) { /* ignore */ }
    await sleep(300);
    try { fs.rmSync(profile, { recursive: true, force: true }); } catch (e) { /* ignore */ }
  }
}
main().then(() => process.exit(0)).catch((err) => { console.error('FATAL', err && err.stack || err); try { fs.writeFileSync(OUT_JSON, JSON.stringify({ error: String(err), checks, shots }, null, 2)); } catch (e) { /* ignore */ } process.exit(1); });
