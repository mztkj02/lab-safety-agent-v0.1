// r892 UI 第二波 · 真浏览器走查（Edge headless + CDP）
// 前置：隔离副本服务已起：D:\XHHinfo\tmp\r892_browser\root，python src/main.py serve --port 8156（无 Key → mock）
// 用法：<node.exe> reports/fusion/qa/ui_wave2_r892_verify.mjs
// 只写 reports/fusion/qa/ui_wave2_r892_shots/ 与 UI_WAVE2_r892_browser.json（隔离副本上的操作不碰真实仓库配置）。
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const ROOT = 'D:\\XHHinfo\\projects\\lab-safety-agent-v0.1';
const QA = path.join(ROOT, 'reports', 'fusion', 'qa');
const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const SHOT_DIR = path.join(QA, 'ui_wave2_r892_shots');
const OUT_JSON = path.join(QA, 'UI_WAVE2_r892_browser.json');
const BASE = 'http://127.0.0.1:8156';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
fs.mkdirSync(SHOT_DIR, { recursive: true });

const checks = [], shots = [], pageErrors = [], consoleErrors = [];
function check(name, ok, detail) {
  const d = detail === undefined ? null : detail;
  checks.push({ name, ok: !!ok, detail: d });
  if (!ok) console.log('FAIL ' + name + ' :: ' + JSON.stringify(d).slice(0, 600));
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
async function go(url, readyExpr, timeout = 30000) {
  await send('Page.navigate', { url });
  await waitFor(`document.readyState==='complete' && (${readyExpr})`, timeout, 'ready ' + url);
  await sleep(400);
}
async function clickTab(id) { await ev(`document.getElementById(${JSON.stringify(id)}).click()`); await sleep(350); }
const apiJson = (url) => ev(`(async () => await (await fetch(${JSON.stringify(url)})).json())()`);

async function main() {
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'labscope-r892-'));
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
    await send('Page.enable'); await send('Runtime.enable'); await send('DOM.enable');
    await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });

    await go(BASE + '/', `!!document.getElementById('runBtn') && document.body.classList.contains('online')`);
    await waitFor(`document.getElementById('serverStatus').innerText.includes('在线')`, 15000, 'online');

    // ================= A. 入口 & 花费 pill
    const tabs = await ev(`JSON.stringify({count: document.querySelectorAll('.tab[role="tab"]').length, ids: ['tab-benchmark','tab-stream','tab-records','tab-settings'].map(i => !!document.getElementById(i))})`);
    const T = JSON.parse(tabs);
    check('tabs_new_entries_present', T.count === 12 && T.ids.every(Boolean), T);
    await waitFor(`/本次 est\\./.test(document.getElementById('costPill').innerText) && /累计 est\\./.test(document.getElementById('costPill').innerText)`, 15000, 'cost pill');
    check('cost_pill_shows_execution_and_total', true, await ev(`document.getElementById('costPill').innerText`));

    // ================= B. 多模型 / API Key 管理
    await clickTab('tab-settings');
    await waitFor(`document.getElementById('profilesList').innerText.length > 5 && !/正在读取/.test(document.getElementById('profilesList').innerText)`, 15000, 'profiles loaded');
    check('profiles_default_migrated_visible', /默认模型/.test(await ev(`document.getElementById('profilesList').innerText`)), (await ev(`document.getElementById('profilesSummary').innerText`)));
    await ev(`document.getElementById('profilesAddToggle').click()`);
    await waitFor(`!document.getElementById('profileFormWrap').hidden`, 5000, 'profile form');
    const SECRET = 'sk-browser-SECRET-r892';
    await ev(`(() => {
      const set = (id, v) => { const el = document.getElementById(id); el.value = v; el.dispatchEvent(new Event('change', { bubbles: true })); };
      set('profileName', '浏览器测试模型');
      set('profileProvider', 'custom');
      set('profileBaseUrl', 'https://example.invalid/v1');
      set('profileModel', 'demo-vl-browser');
      set('profileProtocol', 'openai');
      document.getElementById('profileApiKey').value = ${JSON.stringify(SECRET)};
      document.getElementById('profileTaskRec').checked = true;
      document.getElementById('profileTaskRisk').checked = true;
      document.getElementById('profileTaskOrch').checked = true;
      document.getElementById('profileSaveOnly').click();
      return true;
    })()`);
    await waitFor(`/已保存/.test(document.getElementById('profilesMsg').innerText) && /浏览器测试模型/.test(document.getElementById('profilesList').innerText)`, 15000, 'profile saved');
    const afterAdd = await ev(`JSON.stringify({html: document.documentElement.innerHTML, list: document.getElementById('profilesList').innerText, summary: document.getElementById('profilesSummary').innerText, keyVal: document.getElementById('profileApiKey').value, formHidden: document.getElementById('profileFormWrap').hidden})`);
    const AA = JSON.parse(afterAdd);
    check('profile_added_visible_with_masked_key', /浏览器测试模型/.test(AA.list) && /已配置 · \*\*\*/.test(AA.list) && /demo-vl-browser/.test(AA.list), AA.list.slice(0, 300));
    check('profile_key_never_echoed_in_dom', !AA.html.includes(SECRET) && AA.keyVal === '' && AA.formHidden === true, {formHidden: AA.formHidden, keyVal: AA.keyVal});
    const profApi = await apiJson('/api/profiles');
    const added = (profApi.profiles || []).find(p => p.name === '浏览器测试模型');
    check('profile_api_no_key_echo_and_tasks_saved', !!added && added.has_key === true && added.tasks.orchestrator === true && !JSON.stringify(profApi).includes(SECRET), added && {has_key: added.has_key, tasks: added.tasks});
    check('profiles_three_task_columns_count', /识别 2/.test(AA.summary) && /风险 2/.test(AA.summary) && /统筹 1/.test(AA.summary), AA.summary);
    // 取消「统筹调度AI」→ 状态同步刷新；再勾回。
    await ev(`(() => { const card = [...document.querySelectorAll('#profilesList .r892-prof')].find(c => c.innerText.includes('浏览器测试模型')); card.querySelector('input[data-prof-task="orchestrator"]').click(); return true; })()`);
    await waitFor(`/用途已更新/.test(document.getElementById('profilesMsg').innerText)`, 10000, 'task toggle');
    const s1 = await apiJson('/api/profiles');
    check('profile_task_uncheck_persists', s1.summary.orchestrator === 0, s1.summary);
    await ev(`(() => { const card = [...document.querySelectorAll('#profilesList .r892-prof')].find(c => c.innerText.includes('浏览器测试模型')); card.querySelector('input[data-prof-task="orchestrator"]').click(); return true; })()`);
    await waitFor(`(async () => { const d = await (await fetch('/api/profiles')).json(); return d.summary.orchestrator === 1; })()`, 10000, 'task recheck');
    check('profile_task_recheck_persists', true);
    // 测试连接（example.invalid 不可达 → 中文失败提示；本地失败也可接受）
    await ev(`(() => { const card = [...document.querySelectorAll('#profilesList .r892-prof')].find(c => c.innerText.includes('浏览器测试模型')); card.querySelector('[data-prof-action="test"]').click(); return true; })()`);
    await waitFor(`/连接失败|连接成功/.test(document.getElementById('profilesMsg').innerText)`, 40000, 'profile test result');
    const testMsg = await ev(`document.getElementById('profilesMsg').innerText`);
    check('profile_test_button_reports_result', /连接失败|连接成功/.test(testMsg), testMsg.slice(0, 200));
    // 编辑：名称改了，Key 留空不改（has_key 仍 true，不回显）
    await ev(`(() => { const card = [...document.querySelectorAll('#profilesList .r892-prof')].find(c => c.innerText.includes('浏览器测试模型')); card.querySelector('[data-prof-action="edit"]').click(); return true; })()`);
    await waitFor(`!document.getElementById('profileFormWrap').hidden && document.getElementById('profileName').value === '浏览器测试模型'`, 5000, 'edit form');
    const editCheck = await ev(`JSON.stringify({ph: document.getElementById('profileApiKey').placeholder, val: document.getElementById('profileApiKey').value})`);
    const EC = JSON.parse(editCheck);
    check('profile_edit_key_left_blank_placeholder', EC.val === '' && /已保存，留空不改/.test(EC.ph), EC);
    await ev(`(() => { document.getElementById('profileName').value = '浏览器测试模型2'; document.getElementById('profileSaveOnly').click(); return true; })()`);
    await waitFor(`/浏览器测试模型2/.test(document.getElementById('profilesList').innerText) && document.getElementById('profileFormWrap').hidden`, 10000, 'profile edited');
    const edited = (await apiJson('/api/profiles')).profiles.find(p => p.name === '浏览器测试模型2');
    check('profile_edit_keeps_key_without_echo', !!edited && edited.has_key === true && !(await ev(`document.documentElement.innerHTML`)).includes(SECRET), edited && {has_key: edited.has_key});
    await shot('1440_settings_profiles_benchmark_unused');
    // 删除确认文案 + 真删除（Key 从列表/接口消失）
    await ev(`window.__confirmMsg = null; window.confirm = (m) => { window.__confirmMsg = String(m); return true; }; true`);
    await ev(`(() => { const card = [...document.querySelectorAll('#profilesList .r892-prof')].find(c => c.innerText.includes('浏览器测试模型2')); card.querySelector('[data-prof-action="delete"]').click(); return true; })()`);
    await waitFor(`!/浏览器测试模型2/.test(document.getElementById('profilesList').innerText)`, 10000, 'profile deleted');
    const confirmMsg = await ev(`window.__confirmMsg || ''`);
    check('profile_delete_confirm_mentions_key_revoked', /API Key 与全部用途将一并撤销/.test(confirmMsg), confirmMsg);
    check('profile_deleted_and_key_gone', !JSON.stringify(await apiJson('/api/profiles')).includes(SECRET));
    await shot('1440_settings_profiles');

    // ================= C. 偏好 / 准确率自评
    const prefs0 = await apiJson('/api/preferences');
    check('prefs_loaded_defaults', prefs0.prefs && prefs0.prefs.workers_default === 8 && prefs0.prefs.accuracy_optin === false, prefs0.prefs && prefs0.prefs.workers_default);
    await ev(`(() => {
      document.getElementById('prefDebounce').value = 3;
      document.getElementById('prefWorkers').value = 5;
      document.getElementById('prefHighRiskImmediate').checked = true;
      document.getElementById('prefAccuracyOptin').checked = true;
      document.getElementById('prefSave').click();
      return true;
    })()`);
    await waitFor(`/已保存/.test(document.getElementById('prefMsg').innerText)`, 10000, 'prefs saved');
    const prefs1 = await apiJson('/api/preferences');
    check('prefs_saved_to_server', prefs1.prefs.alert_debounce_frames === 3 && prefs1.prefs.workers_default === 5 && prefs1.prefs.high_risk_immediate === true && prefs1.prefs.accuracy_optin === true, prefs1.prefs && {d: prefs1.prefs.alert_debounce_frames, w: prefs1.prefs.workers_default, hr: prefs1.prefs.high_risk_immediate, opt: prefs1.prefs.accuracy_optin});
    await waitFor(`/n=0/.test(document.getElementById('accuracyBody').innerText)`, 15000, 'accuracy n=0');
    const accText = await ev(`document.getElementById('accuracyBody').innerText`);
    check('accuracy_optin_on_n0_no_fake_percent', /n=0/.test(accText) && /暂时无法估算/.test(accText) && !/\d+\.\d%/.test(accText), accText.slice(0, 200));
    await ev(`document.getElementById('accuracyRefresh').click()`);
    await sleep(1200);
    check('accuracy_refresh_no_error', !/不可用|失败/.test(await ev(`document.getElementById('accuracyBody').innerText`)));
    await ev(`document.getElementById('prefReset').click()`);
    await waitFor(`/已恢复默认/.test(document.getElementById('prefMsg').innerText)`, 10000, 'prefs reset');
    const prefs2 = await apiJson('/api/preferences');
    check('prefs_reset_back_to_defaults', prefs2.prefs.workers_default === 8 && prefs2.prefs.accuracy_optin === false && prefs2.prefs.alert_debounce_frames === 2, prefs2.prefs && {w: prefs2.prefs.workers_default, a: prefs2.prefs.alert_debounce_frames, o: prefs2.prefs.accuracy_optin});
    await waitFor(`/未开启/.test(document.getElementById('accuracyBody').innerText)`, 10000, 'accuracy off');
    check('accuracy_off_shows_not_enabled', true);
    await shot('1440_settings_prefs');

    // ================= D. 模型评测（mock 自检：真 r878 引擎 + 真基准包，不联网）
    await clickTab('tab-benchmark');
    await waitFor(`/预计费用/.test(document.getElementById('benchEstimate').innerText) && document.getElementById('benchDataset').options.length === 2`, 15000, 'bench plan');
    const planTxt = await ev(`document.getElementById('benchEstimate').innerText`);
    check('bench_estimate_cost_and_time_shown', /预计费用/.test(planTxt) && /预计耗时/.test(planTxt) && /est\./.test(planTxt), planTxt.slice(0, 300));
    check('bench_start_disabled_until_confirm', await ev(`document.getElementById('benchStart').disabled === true`));
    await ev(`(() => { const s = document.getElementById('benchDataset'); s.value = 'risk71'; s.dispatchEvent(new Event('change', { bubbles: true })); return true; })()`);
    await waitFor(`[...document.getElementById('benchN').options].some(o => o.value === '71')`, 8000, 'risk71 n options');
    check('bench_dataset_switch_updates_n_options', true);
    await ev(`(() => { const s = document.getElementById('benchDataset'); s.value = 'bbox56'; s.dispatchEvent(new Event('change', { bubbles: true })); return true; })()`);
    await waitFor(`[...document.getElementById('benchN').options].some(o => o.value === '56')`, 8000, 'bbox56 n options');
    await ev(`(() => { const n = document.getElementById('benchN'); n.value = '8'; n.dispatchEvent(new Event('change', { bubbles: true })); document.getElementById('benchMock').checked = true; document.getElementById('benchMock').dispatchEvent(new Event('change', { bubbles: true })); return true; })()`);
    await sleep(800);
    check('bench_start_enabled_after_mock_or_confirm', await ev(`document.getElementById('benchStart').disabled === false`));
    await ev(`document.getElementById('benchStart').click()`);
    await waitFor(`/评测结果/.test(document.getElementById('benchResult').innerText)`, 90000, 'bench result');
    const benchTxt = await ev(`document.getElementById('benchResult').innerText`);
    check('bench_result_shows_ap50_latency_workers_lag_cost', /容器 AP50/.test(benchTxt) && /建议并发/.test(benchTxt) && /预警滞后/.test(benchTxt) && /费用 est\./.test(benchTxt) && /平均 \/ p50 \/ p95 延迟/.test(benchTxt), benchTxt.slice(0, 400));
    check('bench_mock_selfcheck_caveat', /mock 自检/.test(benchTxt) && /不代表任何模型能力/.test(benchTxt), benchTxt.slice(0, 200));
    check('bench_progress_reached_100', await ev(`/已跑 8 \\/ 8/.test(document.getElementById('benchProgress').innerText)`), await ev(`document.getElementById('benchProgress').innerText`));
    await shot('1440_benchmark_result');

    // ================= E. P0-4 思考过程（先跑一次 mock 图片分析）
    await clickTab('tab-result');
    await ev(`(() => { const b = document.querySelector('#sampleGrid button'); if (b) b.click(); return !!b; })()`);
    await sleep(600);
    await ev(`document.getElementById('runBtn').click()`);
    await waitFor(`document.getElementById('resultSummary').hidden === false && document.getElementById('resultHeadline').innerText.length > 2`, 60000, 'image analyze result');
    await sleep(700);
    await clickTab('tab-trace');
    await waitFor(`document.getElementById('thinkingBox').hidden === false && /模型思考 \\/ 判定过程/.test(document.getElementById('thinkingBox').innerText)`, 10000, 'thinking box');
    const thinkTxt = await ev(`document.getElementById('thinkingBox').innerText`);
    check('thinking_has_model_routing_judge_guard_errors', /1\. 本次用了哪个模型/.test(thinkTxt) && /2\. 判官三态与理由/.test(thinkTxt) && /3\. 各风险类型的证据 \/ guard 判定/.test(thinkTxt) && /4\. 失败 \/ 降级信息/.test(thinkTxt) && /最终判定/.test(thinkTxt) && /不是模型的原始思维链/.test(thinkTxt), thinkTxt.slice(0, 500));
    check('thinking_mock_explains_no_real_model', /演示模式|未调用真实模型|mock/.test(thinkTxt), thinkTxt.slice(0, 300));
    check('trace_panel_still_lists_agent_traces', (await ev(`document.getElementById('traces').innerText`)).length > 20, (await ev(`document.getElementById('traces').innerText`)).slice(0, 120));
    await shot('1440_trace_thinking');

    // ================= F. 视频上传 → 1FPS 真分析（mock 帧）
    await clickTab('tab-result');
    await ev(`(async () => {
      const blob = await (await fetch('/r892_demo.mp4')).blob();
      const file = new File([blob], 'r892_demo.mp4', { type: 'video/mp4' });
      const dt = new DataTransfer(); dt.items.add(file);
      const input = document.getElementById('fileInput'); input.files = dt.files;
      input.dispatchEvent(new Event('change', { bubbles: true }));
      return true;
    })()`);
    await sleep(700);
    await ev(`document.getElementById('runBtn').click()`);
    await waitFor(`document.getElementById('videoBox').hidden === false && /1FPS 视频分析/.test(document.getElementById('videoBox').innerText)`, 15000, 'video progress');
    await waitFor(`/视频分析结果/.test(document.getElementById('videoBox').innerText) && /时间线（时间 · 风险 · 证据）/.test(document.getElementById('videoBox').innerText)`, 90000, 'video result');
    const vidTxt = await ev(`document.getElementById('videoBox').innerText`);
    check('video_result_has_timeline_metrics_and_caveats', /视频分析结果/.test(vidTxt) && /measured_fps/.test(vidTxt) && /逐帧记录/.test(vidTxt) && /1 FPS 采样粒度/.test(vidTxt), vidTxt.slice(0, 400));
    check('video_headline_and_simulated_banner', /视频分析完成/.test(await ev(`document.getElementById('resultHeadline').innerText`)) && /演示\/模拟模式/.test(vidTxt), await ev(`document.getElementById('resultHeadline').innerText`));
    check('video_frames_have_thumbnails', await ev(`document.querySelectorAll('#videoBox .r892-thumbs img').length >= 1`), await ev(`document.querySelectorAll('#videoBox .r892-thumbs img').length`));
    await shot('1440_video_result');
    await clickTab('tab-trace');
    await waitFor(`/模型思考 \\/ 判定过程（视频 · 1 FPS）/.test(document.getElementById('thinkingBox').innerText)`, 8000, 'video thinking');
    check('video_trace_thinking_visible', /采样/.test(await ev(`document.getElementById('thinkingBox').innerText`)) && /逐帧结论/.test(await ev(`document.getElementById('thinkingBox').innerText`)));
    await clickTab('tab-result');

    // ================= G. 我的分析记录 + PDF
    await clickTab('tab-records');
    await waitFor(`document.querySelectorAll('#recordsList .r892-rec').length >= 1`, 15000, 'records loaded');
    const recCount = await ev(`document.querySelectorAll('#recordsList .r892-rec').length`);
    const recTxt = await ev(`document.getElementById('recordsList').innerText`);
    check('records_list_loaded_with_actions', recCount >= 1 && /打开/.test(recTxt) && /下载 PDF/.test(recTxt), {count: recCount});
    await shot('1440_records');
    await ev(`document.querySelector('#recordsList [data-rec-open]').click()`);
    await waitFor(`document.getElementById('resultSummary').hidden === false && document.getElementById('resultHeadline').innerText.length > 2 && !/视频分析完成/.test(document.getElementById('resultHeadline').innerText) && !!state.report && !!state.report.sample_id`, 20000, 'record opened');
    check('record_open_shows_result', /场景分析/.test(await ev(`document.getElementById('pageTitle').innerText`)) && (await ev(`document.getElementById('risks').innerText`)).length > 10, await ev(`document.getElementById('resultHeadline').innerText`));
    check('report_page_pdf_button_enabled_after_open', await ev(`!!document.getElementById('dlPdf') && document.getElementById('dlPdf').disabled === false`));
    await clickTab('tab-records');
    const recId = await ev(`document.querySelector('#recordsList [data-rec-open]').dataset.recOpen`);
    const pdf = await ev(`(async () => { const r = await fetch('/api/report/' + encodeURIComponent(${JSON.stringify(recId)}) + '/pdf'); return {status: r.status, ctype: r.headers.get('content-type'), len: (await r.arrayBuffer()).byteLength}; })()`);
    check('record_pdf_endpoint_returns_real_pdf', pdf && pdf.status === 200 && /application\/pdf/.test(pdf.ctype || '') && pdf.len > 1000, pdf);

    // ================= H. 监控流：模板 → 测试连接 → 抓帧预览 → 采集 1FPS
    await clickTab('tab-stream');
    await waitFor(`document.getElementById('streamVendor').options.length >= 5`, 15000, 'stream templates');
    const vendorTxt = await ev(`[...document.getElementById('streamVendor').options].map(o => o.textContent).join(' | ')`);
    check('stream_vendor_templates_loaded', /海康/.test(vendorTxt) && /大华/.test(vendorTxt) && /宇视/.test(vendorTxt) && /TP-LINK/.test(vendorTxt) && /通用/.test(vendorTxt), vendorTxt);
    check('stream_has_credentials_warning', /不回显、不写日志、不保存/.test(await ev(`document.querySelector('#panel-stream .hint').innerText`)));
    await ev(`(() => { document.getElementById('streamUrl').value = 'http://127.0.0.1:8156/r892_demo.mp4'; document.getElementById('streamProbeBtn').click(); return true; })()`);
    await waitFor(`/连接成功|连接失败/.test(document.getElementById('streamMsg').innerText)`, 30000, 'stream probe');
    check('stream_probe_success_with_meta', /连接成功/.test(await ev(`document.getElementById('streamMsg').innerText`)) && /160×120/.test(await ev(`document.getElementById('streamMsg').innerText`)), await ev(`document.getElementById('streamMsg').innerText`));
    await ev(`document.getElementById('streamSnapBtn').click()`);
    await waitFor(`!!document.querySelector('#streamPreview img') && document.getElementById('streamPreview').innerText.includes('ms')`, 30000, 'stream snapshot');
    await waitFor(`document.querySelector('#streamPreview img').naturalWidth > 0`, 10000, 'snapshot image loaded');
    check('stream_snapshot_preview_image', true, await ev(`document.querySelector('#streamPreview img').naturalWidth + 'x' + document.querySelector('#streamPreview img').naturalHeight`));
    await ev(`(() => { const s = document.getElementById('streamMaxFrames'); s.value = '6'; document.getElementById('streamStartBtn').click(); return true; })()`);
    await waitFor(`/采集分析完成|失败/.test(document.getElementById('streamProgress').innerText)`, 90000, 'stream job done');
    const streamTxt = await ev(`document.getElementById('streamProgress').innerText + '\\n' + document.getElementById('streamResult').innerText`);
    const mProg = streamTxt.match(/已处理 (\d+) \/ (\d+)/);
    // 3 秒演示视频按 1FPS 最多 3 帧（请求 6 帧，抓到 3 帧 → total=3）；要求 processed==total 且 ≥1。
    check('stream_collect_done_with_timeline_and_progress', /采集分析完成/.test(streamTxt) && /时间线（时间 · 风险 · 证据）/.test(streamTxt) && !!mProg && mProg[1] === mProg[2] && Number(mProg[1]) >= 1 && /落后实时/.test(streamTxt), streamTxt.slice(0, 500));
    check('stream_simulated_banner_and_frames', /演示\/模拟帧/.test(streamTxt) && /逐帧记录/.test(streamTxt), streamTxt.slice(0, 200));
    await shot('1440_stream_result');

    // ================= I. 手机 390 宽无横向溢出（新页面抽查）
    await send('Emulation.setDeviceMetricsOverride', { width: 390, height: 844, deviceScaleFactor: 1, mobile: true });
    await sleep(500);
    await clickTab('tab-settings');
    await sleep(900);
    const mobileOverflow = await ev(`JSON.stringify({sw: document.documentElement.scrollWidth, iw: window.innerWidth})`);
    const MO = JSON.parse(mobileOverflow);
    check('mobile_settings_no_horizontal_overflow', MO.sw <= MO.iw + 2, MO);
    await shot('390_settings_profiles');
    await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });

    // ================= 汇总
    const result = {
      base: BASE,
      edge: version && version['Browser'],
      ran_at: new Date().toISOString(),
      total: checks.length,
      passed: checks.filter(c => c.ok).length,
      failed: checks.filter(c => !c.ok).length,
      checks, shots, pageErrors, consoleErrors,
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
