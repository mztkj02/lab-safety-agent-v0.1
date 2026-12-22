// GUI_HUMAN_E2E_r897 — 空白 Edge 客户端 + 人类 CDP Input 鼠标键盘 + 真实 API Key 调模型
//
// 约束（对应 lead 的任务）：
//  - 只写 scripts/gui_human_e2e_r897.mjs 与 reports/fusion/qa/GUI_HUMAN_E2E_r897.*（+ 截图目录）。
//  - 所有页面交互都用 CDP Input.dispatchMouseEvent / Input.dispatchKeyEvent / Input.insertText；
//    Runtime.evaluate 只做只读断言、取 rect/文本；没有任何 .click()/.value=/dispatchEvent。
//  - 上传走 Page.setInterceptFileChooserDialog + 鼠标点 #dropzone → Page.fileChooserOpened
//    → DOM.setFileInputFiles。
//  - API Key 只从 Windows User 级环境变量 COMMANDCODE_API_KEY 读入内存（长度 93），
//    Input.insertText 进 password 输入框，绝不写文件/日志/报告；写完做 secret scan。
//  - 临时副本在 D:\XHHinfo\tmp\gui_human_e2e_r897_<时间戳>，复制约定的目录，reports 只有空目录，
//    .env 置空，configs 里所有 api_key 字段清空；Flask 进程 env 也剔除所有 *API_KEY*/*TOKEN*。
//
// 运行（bundled node，无 npm 依赖）：
//   & 'C:\Users\25486\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe' `
//     D:\XHHinfo\projects\lab-safety-agent-v0.1\scripts\gui_human_e2e_r897.mjs
import { spawn, execFileSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import crypto from 'node:crypto';
import net from 'node:net';

const ROOT = 'D:\\XHHinfo\\projects\\lab-safety-agent-v0.1';
const QA = path.join(ROOT, 'reports', 'fusion', 'qa');
const SHOT_DIR = path.join(QA, 'gui_human_e2e_r897_shots');
const OUT_JSON = path.join(QA, 'GUI_HUMAN_E2E_r897.json');
const OUT_RAW = path.join(QA, 'GUI_HUMAN_E2E_r897_raw.txt');
const OUT_SERVER = path.join(QA, 'GUI_HUMAN_E2E_r897_server.log');
const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const PY = path.join(ROOT, '.venv', 'Scripts', 'python.exe');
const SAMPLE_SRC = path.join(ROOT, 'data', 'benchmark56', 'images', 'risk_104.jpg');
const KEY_ENV_NAME = 'COMMANDCODE_API_KEY';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const q = (s) => JSON.stringify(s);
const nowIso = () => new Date().toISOString();

fs.mkdirSync(SHOT_DIR, { recursive: true });

let API_KEY = '';
const report = {
  schema: 'gui-human-e2e-r897-v1',
  started_at: nowIso(),
  purpose: '真实 GUI 端到端：空白 Edge(CDP) + 人类 Input 鼠标键盘 + Windows User 级真实 API Key + 真 Flask 临时副本 + 真模型调用',
  paths: {
    repo: ROOT, script: path.join(ROOT, 'scripts', 'gui_human_e2e_r897.mjs'),
    json: OUT_JSON, raw: OUT_RAW, server_log: OUT_SERVER,
    shots: SHOT_DIR, sample_src: SAMPLE_SRC,
  },
  source_snapshot: {},
  isolation: {},
  browser: {},
  key_env: {},
  settings_ui: {},
  upload: {},
  analyze: null,
  api_calls: { profile_save: null, profile_test: null },
  network_calls: [],
  mouse_actions: [],
  keyboard_actions: [],
  steps: [],
  checks: [],
  screenshots: [],
  page_errors: [],
  console_errors: [],
  log_errors: [],
  timings: {},
  secret_scan: {},
  error: null,
};
const rawLines = [];
function log(...a) {
  const line = a.map((x) => (typeof x === 'string' ? x : JSON.stringify(x))).join(' ');
  rawLines.push(line);
  console.log(line);
}
function check(name, ok, detail) {
  report.checks.push({ name, ok: !!ok, detail: detail === undefined ? null : detail });
  log(ok ? 'PASS' : 'FAIL', name, detail === undefined ? '' : JSON.stringify(detail).slice(0, 600));
  return !!ok;
}
function step(name, detail) {
  report.steps.push({ name, at: nowIso(), detail: detail === undefined ? null : detail });
  log('STEP', name);
}
function runGit(args) {
  try { return execFileSync('git', args, { cwd: ROOT, encoding: 'utf8', timeout: 15000 }).trim(); }
  catch (e) { return null; }
}
function sha256File(f) { return crypto.createHash('sha256').update(fs.readFileSync(f)).digest('hex'); }

// ---------- CDP transport ----------
let ws = null, nextId = 0;
const pending = new Map();
function send(method, params = {}, timeoutMs = 60000) {
  return new Promise((resolve, reject) => {
    const id = ++nextId;
    const timer = setTimeout(() => { pending.delete(id); reject(new Error('CDP timeout: ' + method)); }, timeoutMs);
    pending.set(id, { resolve: (m) => {
      clearTimeout(timer);
      m.error ? reject(new Error(method + ': ' + JSON.stringify(m.error))) : resolve(m.result || {});
    } });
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
  const t0 = Date.now(); let last;
  while (Date.now() - t0 < timeoutMs) {
    try { const v = await fn(); if (v) return v; last = v; }
    catch (e) { last = String(e && e.message || e); }
    await sleep(intervalMs);
  }
  throw new Error('waitUntil timeout: ' + label + ' last=' + JSON.stringify(last).slice(0, 300));
}
async function shot(name) {
  const r = await send('Page.captureScreenshot', { format: 'png' });
  const file = path.join(SHOT_DIR, name + '.png');
  fs.writeFileSync(file, Buffer.from(r.data, 'base64'));
  report.screenshots.push({ name, file: path.relative(ROOT, file), bytes: fs.statSync(file).size });
  log('SHOT', name, fs.statSync(file).size);
}

// ---------- 读 Windows User 级环境变量（只输出给变量，不打印） ----------
function readUserEnvKey(name) {
  const ps = 'powershell.exe';
  const cmd = "[Console]::Out.Write([Environment]::GetEnvironmentVariable('" + name + "','User'))";
  const out = execFileSync(ps, ['-NoProfile', '-NonInteractive', '-Command', cmd], { encoding: 'utf8', timeout: 30000 });
  return String(out || '').replace(/\r?\n$/, '');
}

// ---------- 复制隔离副本，清空 key ----------
function clearKeyFields(obj, hits) {
  if (Array.isArray(obj)) { for (const x of obj) clearKeyFields(x, hits); return; }
  if (!obj || typeof obj !== 'object') return;
  for (const k of Object.keys(obj)) {
    if (/^(api[_-]?key|apikey|authorization|access[_-]?token|refresh[_-]?token|password)$/i.test(k)) {
      if (typeof obj[k] === 'string' && obj[k].trim() !== '') hits.push(k);
      obj[k] = '';
    } else clearKeyFields(obj[k], hits);
  }
}
function countNonEmptyKeyFields(obj) {
  let n = 0;
  if (Array.isArray(obj)) { for (const x of obj) n += countNonEmptyKeyFields(x); return n; }
  if (!obj || typeof obj !== 'object') return 0;
  for (const k of Object.keys(obj)) {
    if (/^(api[_-]?key|apikey|authorization|access[_-]?token|refresh[_-]?token|password)$/i.test(k)) {
      if (typeof obj[k] === 'string' && obj[k].trim() !== '') n++;
    } else n += countNonEmptyKeyFields(obj[k]);
  }
  return n;
}
function makeIsolatedCopy() {
  const stamp = new Date().toISOString().replace(/[-:TZ.]/g, '').slice(0, 14);
  const tmpRoot = path.join('D:\\XHHinfo\\tmp', 'gui_human_e2e_r897_' + stamp);
  fs.mkdirSync(tmpRoot, { recursive: true });
  const dirs = ['app', 'src', 'ui', 'configs', 'rules', 'prompts', 'knowledge', 'config', 'versions', 'memory', 'runs', 'scripts'];
  for (const d of dirs) fs.cpSync(path.join(ROOT, d), path.join(tmpRoot, d), { recursive: true });
  for (const d of ['sessions', 'uploads', 'logs']) fs.mkdirSync(path.join(tmpRoot, 'reports', d), { recursive: true });
  fs.mkdirSync(path.join(tmpRoot, 'samples'), { recursive: true });
  fs.writeFileSync(path.join(tmpRoot, '.env'), '');
  fs.copyFileSync(SAMPLE_SRC, path.join(tmpRoot, 'samples', 'risk_104.jpg'));
  const cleared = {};
  for (const rel of ['configs/llm_config.json', 'configs/llm_profiles.json', 'configs/model_registry.json']) {
    const f = path.join(tmpRoot, rel);
    if (!fs.existsSync(f)) { cleared[rel] = 'missing'; continue; }
    try {
      const j = JSON.parse(fs.readFileSync(f, 'utf8'));
      const hits = [];
      clearKeyFields(j, hits);
      fs.writeFileSync(f, JSON.stringify(j, null, 2) + '\n');
      cleared[rel] = { fields_cleared: hits.length, nonempty_key_fields_after: countNonEmptyKeyFields(j) };
    } catch (e) { cleared[rel] = { parse_error: String(e.message || e) }; }
  }
  report.isolation = {
    tmp_root: tmpRoot,
    copied_dirs: dirs,
    reports_dirs_created: ['sessions', 'uploads', 'logs'],
    env_bytes: fs.statSync(path.join(tmpRoot, '.env')).size,
    cleared,
    upload_copy: path.join(tmpRoot, 'samples', 'risk_104.jpg'),
    upload_copy_sha256: sha256File(path.join(tmpRoot, 'samples', 'risk_104.jpg')),
  };
  return tmpRoot;
}
async function freePort() {
  return new Promise((resolve, reject) => {
    const s = net.createServer();
    s.on('error', reject);
    s.listen(0, '127.0.0.1', () => { const p = s.address().port; s.close(() => resolve(p)); });
  });
}

// ---------- 安全字段抽取（不把整份响应 dump 进报告；绝不存 key） ----------
function sanitizeDeep(v, depth = 0) {
  if (Array.isArray(v)) return v.map((x) => sanitizeDeep(x, depth + 1));
  if (v && typeof v === 'object') {
    const out = {};
    for (const [k, val] of Object.entries(v)) {
      if (/^(api[_-]?key|apikey|authorization|x-api-key|access_token|refresh_token|password)$/i.test(k)) {
        out[k] = val ? '***' : '';
      } else if (depth < 14) out[k] = sanitizeDeep(val, depth + 1);
    }
    return out;
  }
  if (typeof v === 'string' && API_KEY && v.includes(API_KEY)) return v.split(API_KEY).join('***');
  return v;
}
function pickProfileSafe(j) {
  const p = j && (j.profile || j);
  if (!p || typeof p !== 'object') return null;
  const out = {};
  for (const k of ['id', 'name', 'provider', 'base_url', 'model', 'protocol', 'tasks', 'enabled', 'has_key', 'api_key_masked', 'created_at', 'updated_at', 'selected_tasks', 'warnings', 'active_default', 'ok', 'error']) {
    if (p[k] !== undefined) out[k] = p[k];
  }
  return sanitizeDeep(out);
}
function extractAnalyze(j) {
  const rt = (j && typeof j.routing === 'object' && j.routing) ? j.routing : {};
  const pickAttempt = (a) => {
    if (!a || typeof a !== 'object') return a;
    const o = {};
    for (const k of ['backend', 'model', 'ok', 'error_kind', 'latency_s', 'usage']) if (a[k] !== undefined) o[k] = a[k];
    return o;
  };
  const usage = rt.usage_log && Array.isArray(rt.usage_log) ? rt.usage_log : [];
  const rl = Array.isArray(rt.routing_log) ? rt.routing_log : [];
  // r884 的 compact_routing 不放 usage_log；完整 usage_log 在 config.dispatch（顶层 usage/cost 也由它派生）。
  const dsp = j && j.config && typeof j.config.dispatch === 'object' ? j.config.dispatch : null;
  const dspUsageLog = dsp && Array.isArray(dsp.usage_log) ? dsp.usage_log : [];
  const dspUsage = dsp && dsp.usage ? dsp.usage : null;
  return sanitizeDeep({
    top_level_keys: Object.keys(j || {}),
    ok: j.ok, mode: j.mode, analysis_mode: j.analysis_mode, duration_ms: j.duration_ms,
    sample_id: j.sample_id, report_id: j.report_id, strategy_version: j.strategy_version,
    analysis_failed: !!j.analysis_failed, analysis_errors: j.analysis_errors || [],
    analysis_errors_count: Array.isArray(j.analysis_errors) ? j.analysis_errors.length : 0,
    summary: j.summary || null,
    findings_count: Array.isArray(j.findings) ? j.findings.length : null,
    findings: (Array.isArray(j.findings) ? j.findings : []).slice(0, 30).map((f) => ({
      risk_type: f.risk_type, severity: f.severity, status: f.status, needs_human_review: f.needs_human_review,
      evidence: String(f.evidence || '').slice(0, 400), location: String(f.location || '').slice(0, 200),
      confidence: f.confidence, decision: f.decision, coverage_status: f.coverage_status,
    })),
    model_calls: j.model_calls, llm_unconfigured: j.llm_unconfigured,
    usage: j.usage || null, est_cost_usd: j.est_cost_usd === undefined ? null : j.est_cost_usd,
    cost: j.cost || null,
    routing: {
      enabled: rt.enabled, mode: rt.mode, source: rt.source, policy: rt.policy,
      configured_model: rt.configured_model, model_used: rt.model_used,
      calls: rt.calls, attempts_total: rt.attempts_total, failed_calls: rt.failed_calls,
      fallback_used: rt.fallback_used, fallback: rt.fallback, ok: rt.ok,
      total_latency_s: rt.total_latency_s, candidate_order: rt.candidate_order,
      candidate_sources: rt.candidate_sources, excluded: rt.excluded,
      usage: rt.usage || null, usage_log: usage,
      dispatch_usage: dspUsage, dispatch_usage_log: dspUsageLog,
      attempts: (Array.isArray(rt.attempts) ? rt.attempts : []).map(pickAttempt),
      routing_log: rl.slice(0, 30).map((x) => ({
        task: x.task, chosen: x.chosen, model_used: x.model_used, ok: x.ok, error_kind: x.error_kind,
        fallback_used: x.fallback_used, fallback: x.fallback, latency_s: x.latency_s, attempts_total: x.attempts_total,
        candidates: x.candidates,
      })),
    },
    traces_llm: (Array.isArray(j.traces) ? j.traces : []).map((t) => ({
      agent: t.agent, llm_status: t.llm_status, llm_attempted: t.llm_attempted, llm_status_source: t.llm_status_source,
    })),
    decision: j.decision, decision_reasons: j.decision_reasons,
  });
}

// ---------- 鼠标/键盘（全部 CDP Input 域） ----------
async function getRect(selector) {
  return await ev(`(() => { const el = document.querySelector(${q(selector)}); if (!el) return null; const r = el.getBoundingClientRect(); return { x: r.x, y: r.y, w: r.width, h: r.height, cx: r.x + r.width / 2, cy: r.y + r.height / 2, vw: innerWidth, vh: innerHeight }; })()`);
}
async function ensureInView(selector) {
  for (let i = 0; i < 90; i++) {
    const r = await getRect(selector);
    if (!r) throw new Error('element not found: ' + selector);
    if (r.w <= 0 || r.h <= 0) throw new Error('element has no layout box: ' + selector + ' ' + JSON.stringify(r));
    const inside = r.cx >= 0 && r.cx <= r.vw && r.cy >= 0 && r.cy <= r.vh;
    const centered = inside && r.cy >= 90 && r.cy <= r.vh - 90;
    if (centered) return r;
    if (i >= 89 && inside) return r;
    let delta;
    if (r.cy > r.vh - 90) delta = Math.min(600, Math.max(120, r.cy - r.vh / 2));
    else if (r.cy < 90) delta = -Math.min(600, Math.max(120, r.vh / 2 - r.cy));
    else delta = (r.cy < r.vh / 2 ? 120 : -120);
    await send('Input.dispatchMouseEvent', { type: 'mouseWheel', x: Math.round(r.vw / 2), y: Math.round(r.vh / 2), deltaX: 0, deltaY: Math.round(delta) });
    await sleep(220);
  }
  throw new Error('cannot bring into view: ' + selector);
}
async function humanClick(selector, label) {
  const r = await ensureInView(selector);
  const x = Math.round(r.cx), y = Math.round(r.cy);
  await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x, y, button: 'none', buttons: 0 });
  await sleep(70);
  await send('Input.dispatchMouseEvent', { type: 'mousePressed', x, y, button: 'left', buttons: 1, clickCount: 1 });
  await sleep(60);
  await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x, y, button: 'left', buttons: 0, clickCount: 1 });
  await sleep(180);
  report.mouse_actions.push({ label: label || selector, selector, x, y, at: nowIso() });
  return { x, y, r };
}
async function pressKey(key, code, vk, modifiers = 0) {
  const base = { key, code, windowsVirtualKeyCode: vk, nativeVirtualKeyCode: vk, modifiers };
  await send('Input.dispatchKeyEvent', { type: 'rawKeyDown', ...base });
  await send('Input.dispatchKeyEvent', { type: 'keyUp', ...base });
  await sleep(70);
  report.keyboard_actions.push({ key, modifiers, at: nowIso() });
}
async function selectAllThenInsert(selector, text, label) {
  await humanClick(selector, label || ('focus ' + selector));
  await send('Input.dispatchKeyEvent', { type: 'rawKeyDown', key: 'a', code: 'KeyA', windowsVirtualKeyCode: 65, nativeVirtualKeyCode: 65, modifiers: 2 });
  await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'a', code: 'KeyA', windowsVirtualKeyCode: 65, nativeVirtualKeyCode: 65, modifiers: 2 });
  await sleep(60);
  await send('Input.insertText', { text });
  await sleep(160);
  report.keyboard_actions.push({ action: 'insertText', selector, chars: text.length, modifiers: 0, at: nowIso() });
}

// ---------- 主流程 ----------
async function main() {
  report.source_snapshot = {
    head_oneline_2: runGit(['log', '--oneline', '-2']),
    branch: runGit(['branch', '--show-current']),
    ui_sha256: sha256File(path.join(ROOT, 'ui', 'index.html')),
    app_server_sha256: sha256File(path.join(ROOT, 'app', 'server.py')),
    ui_bytes: fs.statSync(path.join(ROOT, 'ui', 'index.html')).size,
    app_server_bytes: fs.statSync(path.join(ROOT, 'app', 'server.py')).size,
  };
  log('SOURCE', JSON.stringify(report.source_snapshot).slice(0, 500));

  // 1) key 从 User 级 env 读入内存（不打印）
  API_KEY = readUserEnvKey(KEY_ENV_NAME);
  const keyLen = API_KEY.length;
  report.key_env = { name: KEY_ENV_NAME, scope: 'User', length: keyLen, value_logged: false };
  log('KEY_ENV', 'length=' + keyLen + ' (value not logged)');
  check('user_env_key_length_93', keyLen === 93, { length: keyLen });

  // 2) 隔离副本
  const tmpRoot = makeIsolatedCopy();
  report.isolation.upload_sha256 = sha256File(SAMPLE_SRC);
  report.isolation.upload_bytes = fs.statSync(SAMPLE_SRC).size;
  log('ISOLATION', JSON.stringify(report.isolation).slice(0, 800));
  check('isolated_copy_created', fs.existsSync(path.join(tmpRoot, 'app', 'server.py')));
  check('isolated_env_empty', report.isolation.env_bytes === 0);
  check('isolated_llm_config_key_empty', report.isolation.cleared['configs/llm_config.json'].nonempty_key_fields_after === 0);
  check('isolated_llm_profiles_key_empty', report.isolation.cleared['configs/llm_profiles.json'].nonempty_key_fields_after === 0);

  // 3) Flask（env 剔除密钥变量）
  const port = await freePort();
  const BASE = 'http://127.0.0.1:' + port;
  report.base = BASE;
  const srvEnv = { ...process.env };
  const removedEnvNames = [];
  for (const k of Object.keys(srvEnv)) {
    if (/API_?KEY|_TOKEN$|SECRET|PASSWORD/i.test(k)) { removedEnvNames.push(k); delete srvEnv[k]; }
  }
  srvEnv.PYTHONIOENCODING = 'utf-8';
  srvEnv.PYTHONUTF8 = '1';
  report.isolation.server_env_secret_names_removed = removedEnvNames;
  report.isolation.server_env_has_commandcode_key = Object.prototype.hasOwnProperty.call(srvEnv, KEY_ENV_NAME);
  let serverOut = '';
  const srv = spawn(PY, ['-X', 'utf8', 'src\\main.py', 'serve', '--host', '127.0.0.1', '--port', String(port)], {
    cwd: tmpRoot, env: srvEnv, stdio: ['ignore', 'pipe', 'pipe'], windowsHide: true,
  });
  const appendServer = (d) => { serverOut += d.toString('utf8'); if (serverOut.length > 60000) serverOut = serverOut.slice(-60000); };
  srv.stdout.on('data', appendServer);
  srv.stderr.on('data', appendServer);
  srv.on('exit', (code) => log('SERVER_EXIT', String(code)));

  let wsPort = 0; let edgeProc = null; let userProfile = null;
  try {
    await waitUntil(async () => {
      try { const r = await fetch(BASE + '/'); if (r.status === 200) return true; } catch (e) { /* not up */ }
      if (srv.exitCode !== null) throw new Error('flask exited code=' + srv.exitCode + ' log=' + serverOut.slice(-1200));
      return false;
    }, 90000, 'flask http ready', 500);
    report.pre = { home_http_status: 200 };
    const preProfiles = await (await fetch(BASE + '/api/profiles')).json();
    report.pre.profiles_count = Array.isArray(preProfiles.profiles) ? preProfiles.profiles.length : null;
    report.pre.profiles_with_key_count = (preProfiles.profiles || []).filter((p) => p.has_key).length;
    report.pre.profiles_names = (preProfiles.profiles || []).map((p) => p.name);
    report.pre.profiles_risk_capable_with_key = (preProfiles.profiles || []).filter((p) => p.has_key && p.enabled && (p.tasks || {}).risk).length;
    report.pre.home_bytes = Buffer.byteLength(await (await fetch(BASE + '/')).text(), 'utf8');
    log('PRE', JSON.stringify(report.pre));
    check('flask_real_http_200', report.pre.home_http_status === 200 && report.pre.home_bytes > 100000, report.pre);
    check('pre_profiles_have_no_usable_key', report.pre.profiles_with_key_count === 0 && report.pre.profiles_risk_capable_with_key === 0, report.pre);

    // 4) 空白 Edge 客户端
    userProfile = fs.mkdtempSync(path.join(os.tmpdir(), 'labscope-human-e2e-r897-'));
    report.browser.profile_created = userProfile;
    report.browser.profile_existed_before = false;
    edgeProc = spawn(EDGE, [
      '--headless=new', '--disable-gpu', '--no-sandbox', '--disable-extensions', '--no-first-run',
      '--no-default-browser-check', '--disable-background-networking', '--disable-component-update',
      '--disable-sync', '--mute-audio', '--remote-debugging-port=0', '--user-data-dir=' + userProfile, 'about:blank',
    ], { stdio: 'ignore', windowsHide: true });
    for (let i = 0; i < 200 && !wsPort; i++) {
      try { wsPort = Number(fs.readFileSync(path.join(userProfile, 'DevToolsActivePort'), 'utf8').split(/\r?\n/)[0]); } catch (e) { /* wait */ }
      if (!wsPort) await sleep(150);
    }
    if (!wsPort) throw new Error('DevToolsActivePort not ready');
    let version = null;
    for (let i = 0; i < 80 && !version; i++) {
      try { const r = await fetch('http://127.0.0.1:' + wsPort + '/json/version'); if (r.ok) version = await r.json(); } catch (e) { /* wait */ }
      if (!version) await sleep(150);
    }
    if (!version) throw new Error('CDP endpoint not ready');
    report.browser.cdp_ws_port = wsPort;
    report.browser.version = version.Browser;
    report.browser.user_agent = version['User-Agent'];
    log('BROWSER', report.browser.version);
    const target = await (await fetch('http://127.0.0.1:' + wsPort + '/json/new?about:blank', { method: 'PUT' })).json();
    ws = new WebSocket(target.webSocketDebuggerUrl);
    await new Promise((res, rej) => { ws.onopen = res; ws.onerror = () => rej(new Error('CDP websocket error')); });
    ws.onmessage = onWsMessage;
    await send('Runtime.enable'); await send('Page.enable'); await send('Network.enable'); await send('Log.enable'); await send('DOM.enable');
    await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
    await send('Page.setInterceptFileChooserDialog', { enabled: true });

    const cookies0 = await send('Network.getAllCookies');
    report.browser.cookies_before_navigation = Array.isArray(cookies0.cookies) ? cookies0.cookies.length : null;
    report.browser.local_storage_blank_before_nav = await ev("(() => { try { return { href: location.href, lsLen: localStorage.length, ssLen: sessionStorage.length, cookie: document.cookie }; } catch (e) { return { href: location.href, note: String(e && e.message) }; } })()");
    log('BLANK', JSON.stringify(report.browser.local_storage_blank_before_nav));
    check('fresh_profile_cookies_empty_before_nav', report.browser.cookies_before_navigation === 0, { cookies: report.browser.cookies_before_navigation });

    await send('Page.navigate', { url: BASE + '/' });
    await waitUntil(async () => await ev("document.readyState === 'complete' && !!document.getElementById('runBtn') && !!document.getElementById('tab-settings') && !!document.getElementById('tab-result')"), 40000, 'home ready');
    await sleep(1500);
    const homeInfo = await ev(`(() => ({ title: document.title, url: location.href, innerWidth: innerWidth, innerHeight: innerHeight, scrollWidth: document.documentElement.scrollWidth,
      navType: (performance.getEntriesByType('navigation')[0] || {}).type, lsKeys: Object.keys(localStorage), ssLen: sessionStorage.length, cookie: document.cookie,
      bodyHead: (document.body.innerText || '').slice(0, 200) }))()`);
    report.browser.home = homeInfo;
    log('HOME', JSON.stringify(homeInfo).slice(0, 500));
    check('blank_client_fresh_nav_no_prior_storage', report.browser.cookies_before_navigation === 0 && !!homeInfo.lsKeys && homeInfo.lsKeys.length === 0, homeInfo);
    await shot('01_home_initial_1440');

    // 5) 鼠标点 tab-settings
    await humanClick('#tab-settings', 'click tab-settings');
    await waitUntil(async () => await ev("(() => { const p = document.getElementById('panel-settings'); return !!p && !p.hidden; })()"), 20000, 'settings panel visible');
    await sleep(700);
    step('settings_tab_opened_by_mouse');
    report.settings_ui.opened_panel_visible = true;
    await shot('02_settings_tab_1440');

    // 6) 鼠标点 profilesAddToggle
    await humanClick('#profilesAddToggle', 'click profilesAddToggle');
    await waitUntil(async () => await ev("(() => { const w = document.getElementById('profileFormWrap'); return !!w && !w.hidden && !!document.getElementById('profilePreset'); })()"), 15000, 'profile form visible');
    await sleep(500);
    step('profile_form_opened_by_mouse');
    report.settings_ui.form_opened = true;
    await shot('03_profile_form_open_1440');

    // 7) 选预设（鼠标点 select → 键盘 ArrowDown×2 → Enter）
    const presetBefore = await ev("document.getElementById('profilePreset').value");
    await humanClick('#profilePreset', 'open profilePreset select');
    await sleep(350);
    await pressKey('ArrowDown', 'ArrowDown', 40);
    await pressKey('ArrowDown', 'ArrowDown', 40);
    await pressKey('Enter', 'Enter', 13);
    await sleep(300);
    let presetValue = await ev("document.getElementById('profilePreset').value");
    if (presetValue !== 'commandcode') {
      log('PRESET_RETRY', 'got ' + presetValue + ', retry with Home + 3x ArrowDown');
      await pressKey('Escape', 'Escape', 27);
      await humanClick('#profilePreset', 'reopen profilePreset select');
      await sleep(300);
      await pressKey('Home', 'Home', 36);
      for (let i = 0; i < 3; i++) await pressKey('ArrowDown', 'ArrowDown', 40);
      await pressKey('Enter', 'Enter', 13);
      await sleep(300);
      presetValue = await ev("document.getElementById('profilePreset').value");
    }
    report.settings_ui.preset_before = presetBefore;
    report.settings_ui.preset_after = presetValue;
    log('PRESET', presetBefore + ' -> ' + presetValue);
    check('preset_selected_commandcode_via_keyboard', presetValue === 'commandcode', { before: presetBefore, after: presetValue });
    const presetApplied = await ev(`(() => ({ provider: document.getElementById('profileProvider').value, base_url: document.getElementById('profileBaseUrl').value, model: document.getElementById('profileModel').value, protocol: document.getElementById('profileProtocol').value, name: document.getElementById('profileName').value }))()`);
    report.settings_ui.preset_applied = presetApplied;
    log('PRESET_APPLIED', JSON.stringify(presetApplied));
    check('preset_applied_commandcode_fields', presetApplied.provider === 'commandcode' && presetApplied.base_url === 'https://api.commandcode.ai/provider/v1' && presetApplied.model === 'deepseek/deepseek-v4.1-flash' && presetApplied.protocol === 'openai', presetApplied);

    // 8) 填名称
    const profileName = 'R897 Human E2E CommandCode';
    await selectAllThenInsert('#profileName', profileName, 'focus profileName');
    report.settings_ui.name = await ev("document.getElementById('profileName').value");
    check('profile_name_filled_by_input', report.settings_ui.name === profileName, report.settings_ui.name);
    await shot('04_preset_and_name_1440');

    // 9) 填 API Key（input type=password；只记录长度）
    await selectAllThenInsert('#profileApiKey', API_KEY, 'focus profileApiKey');
    const keyFieldInfo = await ev("(() => { const el = document.getElementById('profileApiKey'); return { type: el.type, length: el.value.length, selected: el.selectionStart === el.selectionEnd }; })()");
    report.settings_ui.key_field = keyFieldInfo;
    log('KEY_FIELD', JSON.stringify(keyFieldInfo));
    check('api_key_entered_via_keyboard_into_password_field', keyFieldInfo.type === 'password' && keyFieldInfo.length === 93, keyFieldInfo);
    await shot('05_profile_form_filled_masked_1440');
    report.settings_ui.form_values_before_save = await ev("(() => ({ name: document.getElementById('profileName').value, provider: document.getElementById('profileProvider').value, base_url: document.getElementById('profileBaseUrl').value, model: document.getElementById('profileModel').value, protocol: document.getElementById('profileProtocol').value, taskRec: document.getElementById('profileTaskRec').checked, taskRisk: document.getElementById('profileTaskRisk').checked }))()");

    // 10) 鼠标点 profileSaveTest，等真实 /api/profiles + /test
    const tSave = Date.now();
    await humanClick('#profileSaveTest', 'click profileSaveTest');
    const msgOrErr = await waitUntil(async () => {
      const st = await ev("(() => { const m = document.getElementById('profilesMsg'); const b = m ? (m.innerText || '') : ''; return { text: b, len: b.length, busy: !!document.querySelector('#profileSaveTest[disabled]') }; })()");
      if (st.text.includes('连接成功') || st.text.includes('连接失败') || st.text.includes('保存失败')) return st;
      return null;
    }, 90000, 'profile save+test message', 400);
    report.settings_ui.after_save_test = msgOrErr;
    report.timings.profile_save_test_click_to_message_ms = Date.now() - tSave;
    log('PROFILE_MSG', JSON.stringify(msgOrErr).slice(0, 500));
    await sleep(800);
    await shot('06_profile_save_test_result_1440');

    const saveCall = report.api_calls.profile_save;
    const testCall = report.api_calls.profile_test;
    check('profile_save_post_201_ok', !!saveCall && saveCall.status === 201 && saveCall.body && saveCall.body.ok === true, saveCall && { status: saveCall.status, id: saveCall.body && saveCall.body.profile && saveCall.body.profile.id });
    check('profile_save_response_has_key_configured', !!(saveCall && saveCall.body && saveCall.body.profile && saveCall.body.profile.has_key === true), saveCall && saveCall.body && saveCall.body.profile && { has_key: saveCall.body.profile.has_key, masked: saveCall.body.profile.api_key_masked });
    check('profile_test_post_200_ok', !!testCall && testCall.status === 200 && testCall.body && testCall.body.ok === true, testCall && testCall.body && { ok: testCall.body.ok, latency_ms: testCall.body.latency_ms, model: testCall.body.model, protocol: testCall.body.protocol });
    check('profile_test_model_is_deepseek_v41_flash', !!(testCall && testCall.body && testCall.body.model === 'deepseek/deepseek-v4.1-flash'), testCall && testCall.body && testCall.body.model);
    check('profiles_msg_connection_success_rendered', msgOrErr.text.includes('连接成功'), msgOrErr.text.slice(0, 200));
    await waitUntil(async () => !!(report.api_calls.profile_save && report.api_calls.profile_test), 20000, 'profile api bodies captured', 200).catch((e) => log('CAPTURE_WAIT', String(e.message || e)));

    const afterSaveUI = await ev("(() => { const l = document.getElementById('profilesList'); const t = l ? l.innerText : ''; return { textLen: t.length, hasName: t.includes('R897 Human E2E CommandCode'), hasKeyBadge: t.includes('已配置'), formTitle: (document.getElementById('profileFormTitle') || {}).textContent || '' }; })()");
    report.settings_ui.list_after_save = { textLen: afterSaveUI.textLen, hasName: afterSaveUI.hasName, hasKeyBadge: afterSaveUI.hasKeyBadge, formTitle: afterSaveUI.formTitle };
    check('profile_list_renders_saved_profile_with_key_badge', afterSaveUI.hasName && afterSaveUI.hasKeyBadge, report.settings_ui.list_after_save);
    check('no_api_key_in_report_so_far', API_KEY !== '' && !JSON.stringify(report).includes(API_KEY));

    // 如果测试失败，后面仍尝试分析：记录真实结果，不伪造
    // 11) 鼠标点 tab-result
    await humanClick('#tab-result', 'click tab-result');
    await waitUntil(async () => await ev("(() => { const p = document.getElementById('panel-result'); return !!p && !p.hidden; })()"), 20000, 'result panel visible');
    await sleep(800);
    await shot('07_result_tab_before_upload_1440');

    // 12) 上传：拦截文件选择对话框 → 鼠标点 dropzone → fileChooserOpened → DOM.setFileInputFiles
    const chooserPromise = new Promise((resolve, reject) => {
      const timer = setTimeout(() => { fileChooserWaiter = null; reject(new Error('fileChooserOpened timeout')); }, 20000);
      fileChooserWaiter = (p) => { clearTimeout(timer); fileChooserWaiter = null; resolve(p); };
    });
    // dropzone 可能在首屏上方；ensureInView 会滚到它
    await humanClick('#dropzone', 'click dropzone to open file chooser');
    const chooser = await chooserPromise;
    report.upload.file_chooser = { mode: chooser.mode, hasBackendNodeId: !!chooser.backendNodeId, opened_at: nowIso() };
    log('FILECHOOSER', JSON.stringify(report.upload.file_chooser));
    check('page_file_chooser_opened_by_mouse_click', chooser.mode === 'selectSingle' || chooser.mode === 'selectMultiple', chooser.mode);
    const uploadPath = report.isolation.upload_copy;
    await send('DOM.setFileInputFiles', { backendNodeId: chooser.backendNodeId, files: [uploadPath] });
    const fileState = await waitUntil(async () => {
      const st = await ev("(() => { const f = (typeof state !== 'undefined' && state.file) ? state.file : null; if (!f) return null; return { name: f.name, size: f.size, type: f.type, runDisabled: document.getElementById('runBtn').disabled, bodyHasName: (document.body.innerText || '').includes(f.name) }; })()");
      return st && st.size === report.isolation.upload_bytes ? st : null;
    }, 20000, 'state.file after DOM.setFileInputFiles');
    report.upload.after = fileState;
    log('UPLOADED', JSON.stringify(fileState));
    check('file_set_through_fileChooser_backendNodeId', fileState.name === 'risk_104.jpg' && fileState.size === report.isolation.upload_bytes && fileState.type === 'image/jpeg', fileState);
    check('run_button_enabled_after_upload', fileState.runDisabled === false, fileState);
    await sleep(700);
    await shot('08_file_selected_1440');

    // 13) 鼠标点 runBtn，等待真实模型结果
    const tAnalyze = Date.now();
    await humanClick('#runBtn', 'click runBtn');
    report.timings.analyze_click_at = nowIso();
    step('run_clicked_by_mouse');
    await sleep(1000);
    await shot('09_analysis_running_1440');

    const analyzeState = await waitUntil(async () => {
      const st = await ev(`(() => { const s = document.getElementById('resultSummary'); const b = document.getElementById('resultBanner'); const btn = document.getElementById('runBtn');
        return { hasReport: typeof state !== 'undefined' && !!state.report, summaryHidden: s ? s.hidden : null, summaryText: s ? (s.innerText || '').slice(0, 300) : '', bannerText: b ? (b.innerText || '').slice(0, 500) : '', busy: btn && btn.getAttribute('aria-busy') === 'true', headline: (document.getElementById('resultHeadline') || {}).textContent || '' }; })()`);
      if (st.hasReport && st.summaryHidden === false && st.summaryText.length > 15) return { kind: 'report', st };
      if (!st.busy && /分析失败|分析等待超时|已取消等待/.test(st.bannerText)) return { kind: 'ui_error', st };
      return null;
    }, 660000, 'analyze result rendered (real model may take minutes)', 1000);
    report.timings.analyze_click_to_result_dom_ms = Date.now() - tAnalyze;
    await sleep(1500);
    await waitUntil(async () => !!report.analyze, 45000, 'analyze response body captured', 200).catch((e) => log('ANALYZE_BODY_WAIT', String(e.message || e)));
    const resultDom = await ev(`(() => { const s = document.getElementById('resultSummary'); const b = document.getElementById('resultBanner'); const t = document.getElementById('resultTechnicalBody'); const risks = document.getElementById('risks');
      return { summaryHidden: s ? s.hidden : null, summaryText: s ? (s.innerText || '').slice(0, 900) : '', headline: (document.getElementById('resultHeadline') || {}).textContent || '',
        flags: (document.getElementById('resultFlags') || {}).innerText || '', bannerText: b ? (b.innerText || '').slice(0, 1000) : '', risksTextHead: risks ? (risks.innerText || '').slice(0, 700) : '',
        riskCards: risks ? risks.querySelectorAll('article, .risk-card, .risk').length : 0, technicalHidden: (document.getElementById('resultTechnical') || {}).hidden,
        technicalText: t ? (t.innerText || '').slice(0, 900) : '', bodyHasModel: (document.body.innerText || '').includes('deepseek/deepseek-v4.1-flash') }; })()`);
    report.analyze_ui = { ...analyzeState.st, ...resultDom, wait_kind: analyzeState.kind };
    log('RESULT_DOM', JSON.stringify(report.analyze_ui).slice(0, 1000));
    await shot('10_result_rendered_1440');

    const A = report.analyze;
    check('analyze_response_captured', !!A, A && { report_id: A.report_id, mode: A.mode });
    check('analyze_http_200_and_ok', !!A && A.ok === true && A.http_status === 200, A && { status: A.http_status, ok: A.ok });
    check('analysis_not_mock_real_model', !!A && A.mode !== 'mock' && A.usage && (A.usage.total_tokens || 0) > 0, A && { mode: A.mode, usage: A.usage });
    check('analysis_failed_false_and_no_errors', !!A && A.analysis_failed === false && A.analysis_errors_count === 0, A && { analysis_failed: A.analysis_failed, errors: A.analysis_errors });
    check('findings_rendered_or_clear_no_finding', !!A && Array.isArray(A.findings) && (A.findings.length > 0 || resultDom.summaryText.includes('未识别到明确风险')), A && { findings_count: A.findings_count, headline: resultDom.headline });
    check('model_used_is_deepseek_v41_flash', !!A && A.routing && A.routing.model_used === 'deepseek/deepseek-v4.1-flash', A && A.routing && { model_used: A.routing.model_used, configured_model: A.routing.configured_model, calls: A.routing.calls });
    check('model_usage_log_has_tokens', !!A && Array.isArray(A.routing.dispatch_usage_log) && A.routing.dispatch_usage_log.length > 0 && A.routing.dispatch_usage_log.every((u) => u.model === 'deepseek/deepseek-v4.1-flash' && (u.total_tokens || 0) > 0), A && { usage_log_len: A.routing.dispatch_usage_log && A.routing.dispatch_usage_log.length, first: A.routing.dispatch_usage_log && A.routing.dispatch_usage_log[0] });
    check('usage_tokens_positive', !!A && A.usage && A.usage.total_tokens > 0 && A.usage.calls_with_usage > 0, A && A.usage);
    check('cost_records_all_deepseek_v41_flash', !!A && A.cost && Array.isArray(A.cost.records) && A.cost.records.length > 0 && A.cost.records.every((r) => r.model === 'deepseek/deepseek-v4.1-flash' && (r.prompt_tokens + r.completion_tokens) > 0), A && A.cost && A.cost.records && A.cost.records.map((r) => ({ model: r.model, task: r.task, prompt_tokens: r.prompt_tokens, completion_tokens: r.completion_tokens, est_cost_usd: r.est_cost_usd })));
    check('result_summary_visible_in_dom', resultDom.summaryHidden === false && resultDom.summaryText.length > 15, resultDom.summaryText.slice(0, 200));
    check('result_headline_rendered', !!resultDom.headline && resultDom.headline.length > 4, resultDom.headline);

    // 可选：点“查看分析过程”看模型名渲染，再切回结果
    try {
      const traceBtn = '#resultLinks [data-go="trace"]';
      const vis = await ev("(() => { const b = document.querySelector('#resultLinks [data-go=\"trace\"]'); return !!b && !document.getElementById('resultLinks').hidden && b.getClientRects().length > 0; })()");
      if (vis) {
        await humanClick(traceBtn, 'click trace link');
        await waitUntil(async () => await ev("(() => { const b = document.getElementById('thinkingBox'); return !!b && !b.hidden && (b.innerText || '').length > 30; })()"), 20000, 'trace panel visible');
        await sleep(500);
        const traceText = await ev("(document.getElementById('thinkingBox').innerText || '').slice(0, 3000)");
        report.settings_ui.trace_panel = { shown: true, textHead: traceText.slice(0, 800), textHasModel: traceText.includes('deepseek/deepseek-v4.1-flash') };
        check('trace_panel_renders_model_name', traceText.includes('deepseek/deepseek-v4.1-flash'), traceText.slice(0, 300));
        await shot('11_trace_model_used_1440');
        await humanClick('#tab-result', 'click tab-result after trace');
        await sleep(500);
        await shot('12_result_after_trace_1440');
      } else { report.settings_ui.trace_panel = { shown: false, note: 'trace link not visible' }; log('TRACE_SKIP', 'link not visible'); }
    } catch (e) { report.settings_ui.trace_panel = { shown: false, error: String(e && e.message || e) }; log('TRACE_ERR', String(e && e.message || e)); }

    // 14) 报告落盘在隔离副本
    try {
      const dir = path.join(tmpRoot, 'reports', 'sessions');
      const files = [];
      const walk = (d) => { for (const ent of fs.readdirSync(d, { withFileTypes: true })) { const f = path.join(d, ent.name); if (ent.isDirectory()) walk(f); else files.push(f); } };
      walk(dir);
      report.isolation.session_report_files = files.filter((f) => f.endsWith('_report.json')).map((f) => path.relative(tmpRoot, f));
      check('report_persisted_in_isolated_copy', !!(A && report.isolation.session_report_files.some((f) => f.includes(A.report_id))), report.isolation.session_report_files.slice(-5));
    } catch (e) { report.isolation.session_report_files_error = String(e && e.message || e); }

    // 15) 错误计数
    check('zero_page_errors_full_run', report.page_errors.length === 0, report.page_errors.slice(0, 5));
    check('zero_console_errors_full_run', report.console_errors.length === 0, report.console_errors.slice(0, 5));
    check('zero_log_errors_full_run', report.log_errors.length === 0, report.log_errors.slice(0, 5));
    try { await send('Browser.close'); } catch (e) { /* ignore */ }
  } catch (e) {
    report.error = String(e && e.stack || e);
    log('FATAL', report.error.slice(0, 2000));
  } finally {
    try { if (ws) ws.close(); } catch (e) { /* ignore */ }
    try { if (edgeProc) edgeProc.kill(); } catch (e) { /* ignore */ }
    try { if (srv && srv.exitCode === null) srv.kill(); } catch (e) { /* ignore */ }
    await sleep(400);
    report.ended_at = nowIso();
    report.duration_ms = Date.parse(report.ended_at) - Date.parse(report.started_at);
    report.pre = report.pre || {};
    report.summary = {
      checks_total: report.checks.length,
      checks_passed: report.checks.filter((c) => c.ok).length,
      checks_failed: report.checks.filter((c) => !c.ok).length,
      failed_names: report.checks.filter((c) => !c.ok).map((c) => c.name),
      page_errors: report.page_errors.length,
      console_errors: report.console_errors.length,
      log_errors: report.log_errors.length,
      screenshots: report.screenshots.length,
      analyze_mode: report.analyze ? report.analyze.mode : null,
      analyze_failed: report.analyze ? report.analyze.analysis_failed : null,
      model_used: report.analyze && report.analyze.routing ? report.analyze.routing.model_used : null,
      profile_test_ok: !!(report.api_calls.profile_test && report.api_calls.profile_test.body && report.api_calls.profile_test.body.ok === true),
      fatal: report.error || null,
    };
    // secret scan：报告/raw 中不得出现真实 key
    const keyPresent = API_KEY ? JSON.stringify(report).includes(API_KEY) : false;
    report.secret_scan = { report_contains_key: keyPresent, raw_contains_key: API_KEY ? rawLines.join('\n').includes(API_KEY) : false, value_logged: false };
    if (API_KEY && keyPresent) log('SECRET_LEAK_DETECTED_IN_REPORT');
    const jsonText = JSON.stringify(report, null, 2);
    fs.writeFileSync(OUT_JSON, jsonText);
    let rawText = rawLines.join('\n');
    if (API_KEY) rawText = rawText.split(API_KEY).join('***');
    fs.writeFileSync(OUT_RAW, rawText);
    let srvLog = serverOut;
    if (API_KEY) srvLog = srvLog.split(API_KEY).join('***');
    fs.writeFileSync(OUT_SERVER, srvLog);
    log('SUMMARY', JSON.stringify(report.summary));
    log('SECRET_SCAN', JSON.stringify(report.secret_scan));
    if (report.secret_scan.report_contains_key === true) process.exitCode = 2;
    else process.exitCode = (report.summary.checks_failed || report.error) ? 1 : 0;
    API_KEY = '';
  }
}

// ---------- WebSocket 事件 ----------
let fileChooserWaiter = null;
const reqMeta = new Map();
const requestBodies = new Set();
const capturedBodies = new Set();
function kindOf(method, url) {
  try {
    const p = new URL(url).pathname;
    if (method === 'POST' && /^\/api\/profiles$/.test(p)) return 'profile_save';
    if (method === 'POST' && /^\/api\/profiles\/[^/]+\/test$/.test(p)) return 'profile_test';
    if (method === 'POST' && /^\/api\/analyze$/.test(p)) return 'analyze';
  } catch (e) { /* ignore */ }
  return null;
}
async function captureBody(requestId, kind) {
  if (capturedBodies.has(requestId)) return;
  capturedBodies.add(requestId);
  try {
    const b = await send('Network.getResponseBody', { requestId });
    const txt = b.base64Encoded ? Buffer.from(b.body, 'base64').toString('utf8') : b.body;
    let j = null; try { j = JSON.parse(txt); } catch (e) { /* non-json */ }
    if (kind === 'profile_save') {
      const row = report.network_calls.find((x) => x.requestId === requestId);
      const body = j ? { ok: j.ok, profile: pickProfileSafe(j.profile), error: j.error } : { parse_error: true, head: txt.slice(0, 200) };
      report.api_calls.profile_save = { status: row ? row.status : null, body };
      log('CAPTURE', kind, 'status=' + (row && row.status), 'id=' + (body.profile && body.profile.id));
    } else if (kind === 'profile_test') {
      const row = report.network_calls.find((x) => x.requestId === requestId);
      report.api_calls.profile_test = { status: row ? row.status : null, body: j ? sanitizeDeep(j) : null };
      log('CAPTURE', kind, 'status=' + (row && row.status), 'ok=' + (j && j.ok), 'latency_ms=' + (j && j.latency_ms));
    } else if (kind === 'analyze') {
      const row = report.network_calls.find((x) => x.requestId === requestId);
      report.analyze = j ? { ...extractAnalyze(j), http_status: row ? row.status : null, body_len: txt.length, captured_at: nowIso() } : { http_status: row ? row.status : null, body_len: txt.length, non_json_head: txt.slice(0, 300) };
      report.timings.analyze_response_received_at = nowIso();
      log('CAPTURE', kind, 'status=' + (row && row.status), 'body_len=' + txt.length, 'mode=' + (j && j.mode), 'analysis_failed=' + (j && j.analysis_failed));
    }
  } catch (e) {
    capturedBodies.delete(requestId);
    log('BODY_CAPTURE_RETRY', kind, String(e && e.message || e).slice(0, 200));
  }
}
async function onWsMessage(event) {
  let msg; try { msg = JSON.parse(event.data); } catch { return; }
  if (msg.id && pending.has(msg.id)) { const p = pending.get(msg.id); pending.delete(msg.id); p.resolve(msg); return; }
  const m = msg.method, p = msg.params || {};
  try {
    if (m === 'Runtime.exceptionThrown') {
      const d = p.exceptionDetails || {};
      report.page_errors.push({ text: d.text || (d.exception && d.exception.description) || '', url: d.url || '', line: d.lineNumber, column: d.columnNumber, at: nowIso() });
      log('PAGEERROR', JSON.stringify(d).slice(0, 400));
    } else if (m === 'Runtime.consoleAPICalled') {
      if (p.type === 'error' || p.type === 'assert') {
        const txt = (p.args || []).map((a) => a.value !== undefined ? String(a.value) : (a.description || a.type)).join(' ');
        report.console_errors.push({ type: p.type, text: txt.slice(0, 800), at: nowIso() });
        log('CONSOLE_ERROR', txt.slice(0, 400));
      }
    } else if (m === 'Log.entryAdded') {
      const e = p.entry || {};
      if (e.level === 'error') { report.log_errors.push({ text: e.text || '', source: e.source || '', url: e.url || '', at: nowIso() }); log('LOG_ERROR', JSON.stringify(e).slice(0, 300)); }
    } else if (m === 'Network.requestWillBeSent') {
      const url = p.request && p.request.url || ''; const method = p.request && p.request.method || 'GET';
      reqMeta.set(p.requestId, { url, method });
      const kind = kindOf(method, url);
      if (kind) {
        const row = { requestId: p.requestId, kind, url, method, at: nowIso() };
        report.network_calls.push(row);
        log('REQ', kind, method, url);
      }
    } else if (m === 'Network.responseReceived') {
      const url = p.response && p.response.url || ''; const meta = reqMeta.get(p.requestId) || {};
      const row = report.network_calls.find((x) => x.requestId === p.requestId);
      if (row) { row.status = p.response.status; row.mime = p.response.mimeType; row.responded_at = nowIso(); log('RESP', row.kind, p.response.status, url); }
      const kind = row ? row.kind : kindOf(meta.method, url);
      if (kind) await captureBody(p.requestId, kind);
    } else if (m === 'Network.loadingFinished') {
      const row = report.network_calls.find((x) => x.requestId === p.requestId);
      if (row && !capturedBodies.has(p.requestId)) await captureBody(p.requestId, row.kind);
      if (row) row.finished_at = nowIso();
    } else if (m === 'Page.fileChooserOpened') {
      report.upload = report.upload || {};
      report.upload.file_chooser_event_at = nowIso();
      if (fileChooserWaiter) fileChooserWaiter(p);
    }
  } catch (e) { log('EVENT_ERROR', m, String(e && e.message || e)); }
}

main().catch(async (e) => {
  report.error = String(e && e.stack || e);
  log('FATAL', report.error.slice(0, 2000));
  // main 的 finally 负责写文件；如果 main 在 try 之前抛（例如 key 读不到），这里兜底
  if (!fs.existsSync(OUT_JSON)) {
    report.ended_at = nowIso();
    report.summary = { checks_total: report.checks.length, checks_passed: report.checks.filter((c) => c.ok).length, checks_failed: report.checks.filter((c) => !c.ok).length, fatal: report.error };
    try { fs.writeFileSync(OUT_JSON, JSON.stringify(report, null, 2)); fs.writeFileSync(OUT_RAW, rawLines.join('\n')); } catch (e2) { /* ignore */ }
    process.exitCode = 1;
  }
});
