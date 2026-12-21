// r893 · 真浏览器走查（Edge headless + CDP）：模型评测「用哪个模型评测」下拉 → POST /api/benchmark/run 带 profile_id
// 前置：隔离副本 D:\XHHinfo\tmp\r893_browser\root 已起服务（.env 无 Key → mock）：
//   cd D:\XHHinfo\tmp\r893_browser\root && <venv python> -X utf8 src\main.py serve --port 8160
// 用法：<bundled node.exe> reports/fusion/qa/profiles_wiring_r893_verify.mjs
// 产物：reports/fusion/qa/PROFILES_WIRING_r893_browser.json + reports/fusion/qa/profiles_wiring_r893_shots/*.png
// 隔离副本上新增的 profiles 只写 tmp，不碰真实仓库 configs / 台账。
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const ROOT = 'D:\\XHHinfo\\projects\\lab-safety-agent-v0.1';
const QA = path.join(ROOT, 'reports', 'fusion', 'qa');
const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const SHOT_DIR = path.join(QA, 'profiles_wiring_r893_shots');
const OUT_JSON = path.join(QA, 'PROFILES_WIRING_r893_browser.json');
const BASE = 'http://127.0.0.1:8160';
const SECRET = 'sk-browser-SECRET-r893-abcdef';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
fs.mkdirSync(SHOT_DIR, { recursive: true });

const checks = [], shots = [], pageErrors = [], consoleErrors = [], net = [];
function check(name, ok, detail) {
  const d = detail === undefined ? null : detail;
  checks.push({ name, ok: !!ok, detail: d });
  if (!ok) console.log('FAIL ' + name + ' :: ' + JSON.stringify(d).slice(0, 800));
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
async function waitNode(pred, timeout = 15000, label = '') {
  const t0 = Date.now();
  while (Date.now() - t0 < timeout) {
    if (pred()) return true;
    await sleep(120);
  }
  throw new Error('waitNode timeout: ' + label);
}
async function shot(name) {
  const r = await send('Page.captureScreenshot', { format: 'png' });
  const file = path.join(SHOT_DIR, name + '.png');
  fs.writeFileSync(file, Buffer.from(r.data, 'base64'));
  shots.push({ name, file, bytes: fs.statSync(file).size });
}
async function go(url, readyExpr, timeout = 30000) {
  await send('Page.navigate', { url });
  await waitFor(`document.readyState==='complete' && (${readyExpr})`, timeout, 'ready ' + url);
  await sleep(400);
}
async function clickTab(id) { await ev(`document.getElementById(${JSON.stringify(id)}).click()`); await sleep(350); }
const apiJson = (url) => ev(`(async () => await (await fetch(${JSON.stringify(url)})).json())()`);
const postJson = (url, body) => ev(`(async () => {
  const r = await fetch(${JSON.stringify(url)}, {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(${JSON.stringify(body)})});
  return {status: r.status, body: await r.json()};
})()`);
const setSelect = async (id, value) => {
  await ev(`(() => { const el = document.getElementById(${JSON.stringify(id)}); el.value = ${JSON.stringify(value)}; el.dispatchEvent(new Event('change', {bubbles: true})); return el.value; })()`);
  await sleep(200);
};
const optSnapshot = () => ev(`JSON.stringify([...document.querySelectorAll('#benchModel option')].map(o => ({value: o.value, text: o.textContent, disabled: o.disabled})))`);
const planReqs = () => net.filter(x => x.url.includes('/api/benchmark/plan'));
const runReqs = () => net.filter(x => x.url.includes('/api/benchmark/run') && x.method === 'POST');

async function main() {
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'labscope-r893-'));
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
      if (msg.method === 'Network.requestWillBeSent') {
        const rq = msg.params.request || {};
        if (rq.url && rq.url.includes('/api/benchmark/')) {
          net.push({ url: rq.url, method: rq.method, postData: rq.postData || '', ts: Date.now() });
        }
      }
    };
    await send('Page.enable'); await send('Runtime.enable'); await send('DOM.enable'); await send('Network.enable');
    await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });

    // ============ A. 打开页面 → 模型评测 tab → 初始下拉（无 Key、未配置档案时）
    await go(BASE + '/', `!!document.getElementById('runBtn') && document.body.classList.contains('online')`);
    await waitFor(`document.getElementById('serverStatus').innerText.includes('在线')`, 15000, 'online');
    await clickTab('tab-benchmark');
    await waitFor(`r892.bench.loaded === true && r892.bench.modelsLoaded === true && document.querySelectorAll('#benchModel option').length >= 1 && /已选/.test(document.getElementById('benchModelHint').innerText)`, 20000, 'benchmark init');
    const init = JSON.parse(await ev(`JSON.stringify({
      ds: [...document.querySelectorAll('#benchDataset option')].map(o => o.value),
      models: [...document.querySelectorAll('#benchModel option')].map(o => ({value: o.value, text: o.textContent, disabled: o.disabled})),
      val: document.getElementById('benchModel').value,
      hint: document.getElementById('benchModelHint').innerText,
      est: document.getElementById('benchEstimate').innerText,
      startDisabled: document.getElementById('benchStart').disabled,
      modelOptions: r892.bench.modelOptions,
      html: document.documentElement.innerHTML
    })`));
    check('benchmark_tab_loaded_with_dataset_and_model_options',
      JSON.stringify(init.ds) === JSON.stringify(['bbox56', 'risk71']) && init.models.length >= 1
      && Array.isArray(init.modelOptions.bbox56) && init.modelOptions.bbox56.length >= 1
      && Array.isArray(init.modelOptions.risk71) && init.modelOptions.risk71.length >= 1,
      { ds: init.ds, models: init.models, optCounts: { bbox56: init.modelOptions.bbox56.length, risk71: init.modelOptions.risk71.length } });
    const curOpt = init.models.find(o => o.value === '');
    check('initial_current_option_says_unusable_and_mock_only',
      !!curOpt && /当前生效模型/.test(curOpt.text) && /不可用/.test(curOpt.text) && /mock/.test(curOpt.text),
      curOpt);
    check('initial_hint_has_name_usage_state',
      /已选/.test(init.hint) && /用途/.test(init.hint) && /模型设置/.test(init.hint),
      init.hint.slice(0, 300));
    check('initial_start_disabled_and_plan_no_profile_id',
      init.startDisabled === true && planReqs().every(r => !/[?&]profile_id=/.test(r.url)),
      { startDisabled: init.startDisabled, plans: planReqs().map(r => r.url) });
    await shot('1440_bench_initial_no_key');

    // 无 Key 时：勾「真实确认」仍不能开始（当前模型不可用）；改勾 mock 后可以开始（mock 自检不被断）
    await ev(`document.getElementById('benchConfirm').click()`); await sleep(150);
    const dConfirm = await ev(`document.getElementById('benchStart').disabled`);
    await ev(`document.getElementById('benchConfirm').click(); document.getElementById('benchMock').click()`); await sleep(250);
    const dMock = await ev(`document.getElementById('benchStart').disabled`);
    check('no_key_real_confirm_disabled_but_mock_enabled', dConfirm === true && dMock === false, { dConfirm, dMock });
    await ev(`document.getElementById('benchMock').click()`); await sleep(150);  // 复位，后面按需再勾

    // ============ B. 建档案：双用途 / 仅识别 / 无 Key / 停用
    const ids = {};
    const mk = async (key, body) => {
      const r = await postJson('/api/profiles', body);
      if (r.status !== 201) throw new Error('create profile failed: ' + JSON.stringify(r));
      ids[key] = r.body.profile.id;
    };
    await mk('both', { name: '浏览器双用途VL', provider: 'custom', base_url: 'https://both.invalid/v1', model: 'browser-both-vl', api_key: SECRET, protocol: 'openai', tasks: { recognition: true, risk: true, orchestrator: false } });
    await mk('rec', { name: '浏览器仅识别VL', provider: 'custom', base_url: 'https://rec.invalid/v1', model: 'browser-rec-vl', api_key: SECRET, protocol: 'openai', tasks: { recognition: true, risk: false, orchestrator: false } });
    await mk('nokey', { name: '浏览器无KeyVL', provider: 'custom', base_url: 'https://nokey.invalid/v1', model: 'browser-nokey-vl', api_key: '', protocol: 'openai', tasks: { recognition: true, risk: true, orchestrator: false } });
    await mk('disabled', { name: '浏览器停用VL', provider: 'custom', base_url: 'https://disabled.invalid/v1', model: 'browser-disabled-vl', api_key: SECRET, protocol: 'openai', tasks: { recognition: false, risk: false, orchestrator: false } });
    await ev(`loadBenchDatasets()`);
    await waitFor(`r892.bench.modelOptions.bbox56.length >= 5 && document.querySelectorAll('#benchModel option').length >= 5`, 15000, 'model options after profiles');
    await waitFor(`/已选/.test(document.getElementById('benchModelHint').innerText) && /可用/.test(document.getElementById('benchModelHint').innerText)`, 8000, 'hint usable');

    // ============ C. bbox56：仅识别档案可选；无 Key / 未勾识别 → 置灰并写原因；停用档案不出现
    const bb = JSON.parse(await optSnapshot());
    const by = (v) => bb.find(o => o.value === v);
    check('bbox_options_include_current_and_enabled_profiles_not_disabled',
      bb.some(o => o.value === '') && !!by(ids.both) && !!by(ids.rec) && !!by(ids.nokey) && !by(ids.disabled),
      { ids, texts: bb.map(o => ({ v: o.value, text: o.text.slice(0, 100), dis: o.disabled })) });
    check('bbox_both_profile_option_has_name_usage_usable',
      !!by(ids.both) && by(ids.both).disabled === false && /浏览器双用途VL/.test(by(ids.both).text)
      && /browser-both-vl/.test(by(ids.both).text) && /可用/.test(by(ids.both).text) && /识别/.test(by(ids.both).text),
      by(ids.both));
    check('bbox_rec_profile_option_selectable',
      !!by(ids.rec) && by(ids.rec).disabled === false && /浏览器仅识别VL/.test(by(ids.rec).text) && /识别/.test(by(ids.rec).text),
      by(ids.rec));
    check('bbox_nokey_profile_option_disabled_with_reason',
      !!by(ids.nokey) && by(ids.nokey).disabled === true && /不可用/.test(by(ids.nokey).text) && /API Key/.test(by(ids.nokey).text),
      by(ids.nokey));
    const dsResp = await apiJson('/api/benchmark/datasets');
    check('datasets_api_has_no_key_echo', !JSON.stringify(dsResp).includes(SECRET) && !(await ev(`document.documentElement.innerHTML`)).includes(SECRET));
    await shot('1440_bbox_model_dropdown');

    // 选「仅识别」→ hint 显示名字/用途/可用，plan 请求带 profile_id 且估算用该档案模型
    await setSelect('benchModel', ids.rec);
    await waitFor(`/已选/.test(document.getElementById('benchModelHint').innerText) && /浏览器仅识别VL/.test(document.getElementById('benchModelHint').innerText) && !!document.querySelector('#benchModelHint .r892-badge.on')`, 8000, 'rec hint');
    await waitFor(`/档案「浏览器仅识别VL」/.test(document.getElementById('benchEstimate').innerText) && /识别 recognition/.test(document.getElementById('benchEstimate').innerText)`, 12000, 'rec plan');
    await waitNode(() => planReqs().some(r => r.url.includes(`profile_id=${ids.rec}`) && r.url.includes('dataset=bbox56')), 8000, 'plan rec profile_id');
    const recPlanReq = planReqs().filter(r => r.url.includes(`profile_id=${ids.rec}`)).slice(-1)[0];
    const recHint = await ev(`document.getElementById('benchModelHint').innerText`);
    check('select_rec_profile_hint_and_plan_use_it',
      /用途.*识别/.test(recHint) && /可用/.test(recHint) && recPlanReq.url.includes(`profile_id=${ids.rec}`),
      { hint: recHint.slice(0, 300), plan: recPlanReq.url });
    await shot('1440_bbox_rec_profile_selected');

    // ============ D. 切到 risk71：仅识别档案置灰（未勾风险分析），自动落到可用的双用途档案
    await setSelect('benchDataset', 'risk71');
    await waitFor(`/已选/.test(document.getElementById('benchModelHint').innerText) && /浏览器双用途VL/.test(document.getElementById('benchModelHint').innerText)`, 12000, 'risk auto-select usable profile');
    const rk = JSON.parse(await optSnapshot());
    const rby = (v) => rk.find(o => o.value === v);
    check('risk_rec_only_option_disabled_with_missing_risk_usage',
      !!rby(ids.rec) && rby(ids.rec).disabled === true && /不可用/.test(rby(ids.rec).text) && /风险分析/.test(rby(ids.rec).text),
      rby(ids.rec));
    check('risk_both_profile_selectable_and_autoselected',
      !!rby(ids.both) && rby(ids.both).disabled === false && (await ev(`document.getElementById('benchModel').value`)) === ids.both,
      rby(ids.both));
    await waitFor(`/档案「浏览器双用途VL」/.test(document.getElementById('benchEstimate').innerText) && /风险分析 risk/.test(document.getElementById('benchEstimate').innerText)`, 12000, 'risk plan');
    await waitNode(() => planReqs().some(r => r.url.includes(`profile_id=${ids.both}`) && r.url.includes('dataset=risk71')), 8000, 'plan risk both');
    check('switch_dataset_refetches_plan_with_both_profile', true, planReqs().slice(-1)[0]);
    await shot('1440_risk71_dropdown');

    // ============ E. 回 bbox56 → 选「仅识别」→ 勾 mock → 跑 n=8 → 抓 POST body 与结果里的 profile_id
    await setSelect('benchDataset', 'bbox56');
    await sleep(300);
    await setSelect('benchModel', ids.rec);
    await waitFor(`/档案「浏览器仅识别VL」/.test(document.getElementById('benchEstimate').innerText)`, 12000, 'bbox rec plan again');
    await setSelect('benchN', '8');
    await setSelect('benchWorkers', '4');
    await ev(`(() => { const m = document.getElementById('benchMock'); if (!m.checked) m.click(); return m.checked; })()`);
    await sleep(300);
    await waitFor(`document.getElementById('benchStart').disabled === false`, 5000, 'start enabled for mock');
    const runsBefore = runReqs().length;
    await ev(`document.getElementById('benchStart').click()`);
    await waitFor(`!!r892.bench.job && r892.bench.job.status === 'done' && !!r892.bench.job.result && /评测结果/.test(document.getElementById('benchResult').innerText)`, 90000, 'bbox mock benchmark done');
    await waitNode(() => runReqs().length > runsBefore, 5000, 'run request captured');
    const run1 = runReqs().slice(-1)[0];
    let run1Body = {};
    try { run1Body = JSON.parse(run1.postData || '{}'); } catch (e) { /* handled by check */ }
    const job1 = JSON.parse(await ev(`JSON.stringify({job: r892.bench.job, txt: document.getElementById('benchResult').innerText, prog: document.getElementById('benchProgress').innerText})`));
    check('run1_post_body_carries_selected_profile_id',
      run1Body.profile_id === ids.rec && run1Body.dataset === 'bbox56' && run1Body.mock === true && run1Body.n === 8,
      { body: run1Body });
    check('run1_job_and_result_record_profile_and_task',
      job1.job.profile_id === ids.rec && job1.job.profile_name === '浏览器仅识别VL'
      && job1.job.result.profile_id === ids.rec && job1.job.result.source === 'mock'
      && job1.job.result.model === 'mock-selfcheck' && job1.job.result.task === 'recognition' && job1.job.result.mock_selfcheck === true,
      { job_id: job1.job.job_id, profile_id: job1.job.profile_id, result_profile_id: job1.job.result.profile_id, task: job1.job.result.task, model: job1.job.result.model, source: job1.job.result.source });
    check('run1_result_dom_shows_profile_badge_mock_note_and_task',
      /评测结果/.test(job1.txt) && /档案 浏览器仅识别VL/.test(job1.txt) && /mock 自检已收到所选档案/.test(job1.txt)
      && /评测模型 \/ 来源/.test(job1.txt) && /用途 recognition/.test(job1.txt),
      job1.txt.slice(0, 700));
    await shot('1440_benchmark_mock_bbox_rec_profile');

    // ============ F. 再跑 risk71 + 双用途档案（mock，n=8），验证 task=risk 与 profile 传参
    await setSelect('benchDataset', 'risk71');
    await waitFor(`/已选/.test(document.getElementById('benchModelHint').innerText) && /浏览器双用途VL/.test(document.getElementById('benchModelHint').innerText)`, 12000, 'risk auto both');
    await sleep(300);
    const runs2Before = runReqs().length;
    await waitFor(`document.getElementById('benchStart').disabled === false`, 5000, 'start enabled risk');
    await ev(`document.getElementById('benchStart').click()`);
    await waitFor(`!!r892.bench.job && r892.bench.job.status === 'done' && !!r892.bench.job.result && /评测结果/.test(document.getElementById('benchResult').innerText) && r892.bench.job.dataset === 'risk71'`, 90000, 'risk mock benchmark done');
    await waitNode(() => runReqs().length > runs2Before, 5000, 'risk run request captured');
    const run2 = runReqs().slice(-1)[0];
    let run2Body = {};
    try { run2Body = JSON.parse(run2.postData || '{}'); } catch (e) { /* handled */ }
    const job2 = JSON.parse(await ev(`JSON.stringify({job: r892.bench.job, txt: document.getElementById('benchResult').innerText})`));
    check('run2_risk_post_body_carries_both_profile_id',
      run2Body.profile_id === ids.both && run2Body.dataset === 'risk71' && run2Body.mock === true,
      { body: run2Body });
    check('run2_risk_result_profile_task_dom',
      job2.job.profile_id === ids.both && job2.job.result.profile_id === ids.both
      && job2.job.result.task === 'risk' && /档案 浏览器双用途VL/.test(job2.txt) && /用途 risk/.test(job2.txt),
      { profile_id: job2.job.profile_id, task: job2.job.result.task, text: job2.txt.slice(0, 500) });
    await shot('1440_benchmark_mock_risk_both_profile');

    // 下拉开合后的选项与值仍一致（可见文字含「用哪个模型评测」）。
    // 渲染后 hint 是「已选 / 模型 / 用途 / 来源 / 是否可用」动态说明；静态占位文案里的
    // 「下拉来自 /api/benchmark/datasets 的 model_options」只在加载前可见，故按动态文案断言。
    const labelTxt = await ev(`document.querySelector('label[for="benchModel"]').innerText`);
    const hintTxt = await ev(`document.getElementById('benchModelHint').innerText`);
    check('dropdown_label_and_hint_visible',
      /用哪个模型评测/.test(labelTxt)
      && /已选/.test(hintTxt) && /base_url \/ model \/ key/.test(hintTxt) && /用途校验/.test(hintTxt),
      { label: labelTxt, hint: String(hintTxt).slice(0, 400) });

    // 收尾：读一下 mock 评测后的成本台账（mock 不应写账）
    const cost = await apiJson('/api/cost/summary');
    check('mock_benchmark_does_not_write_cost_ledger', Number(cost.all.calls) === 0 && Number(cost.all.est_cost_usd || 0) === 0, cost.all);

    // ============ G. 手机 390 宽：评测页无横向溢出
    await send('Emulation.setDeviceMetricsOverride', { width: 390, height: 844, deviceScaleFactor: 1, mobile: true });
    await sleep(600);
    const MO = JSON.parse(await ev(`JSON.stringify({sw: document.documentElement.scrollWidth, iw: window.innerWidth})`));
    check('mobile_benchmark_no_horizontal_overflow', MO.sw <= MO.iw + 2, MO);
    await shot('390_benchmark_model_dropdown');
    await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });

    const result = {
      base: BASE, edge: version && version['Browser'], ran_at: new Date().toISOString(),
      total: checks.length, passed: checks.filter(c => c.ok).length, failed: checks.filter(c => !c.ok).length,
      checks, shots,
      profile_ids: ids,
      benchmark_requests: net.map(x => ({ method: x.method, url: x.url, post: (x.postData || '').slice(0, 500) })),
      pageErrors, consoleErrors,
    };
    fs.writeFileSync(OUT_JSON, JSON.stringify(result, null, 2));
    console.log(`CHECKS ${result.passed}/${result.total} passed, pageErrors=${pageErrors.length} consoleErrors=${consoleErrors.length}`);
    if (result.failed) process.exitCode = 2;
  } finally {
    try { ws && ws.close(); } catch (e) { /* ignore */ }
    try { proc.kill(); } catch (e) { /* ignore */ }
  }
}
main().catch((e) => { console.error('VERIFY ERROR', e && e.stack || e); process.exitCode = 1; });
