// r877 首屏前门 · 真实浏览器走查（Edge headless + CDP）
// 前置：pwsh -File reports\fusion\qa\ui_frontdoor_r877_build_temp.ps1，然后在该隔离副本跑
//       .venv\Scripts\python.exe src\main.py serve --port 8139（管理后台任务）。
// 用法：node reports/fusion/qa/ui_frontdoor_r877_verify.mjs
// 只写 reports/fusion/qa/ui_frontdoor_r877_shots/ 与 UI_FRONTDOOR_r877.json；不碰仓库其它文件。
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';

const ROOT = 'D:\\XHHinfo\\projects\\lab-safety-agent-v0.1';
const QA_DIR = path.join(ROOT, 'reports', 'fusion', 'qa');
const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const BASE = 'http://127.0.0.1:8139';
const TMP_ROOT = 'D:\\XHHinfo\\tmp\\r877_frontdoor\\root';
const SHOT_DIR = path.join(QA_DIR, 'ui_frontdoor_r877_shots');
const OUT_JSON = path.join(QA_DIR, 'UI_FRONTDOOR_r877.json');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

fs.mkdirSync(SHOT_DIR, { recursive: true });
const checks = [];
const shots = [];
const pageErrors = [];
const consoleErrors = [];
const expectedHttpNoise = [];
function check(name, ok, detail) {
  checks.push({ name, ok: !!ok, detail: detail === undefined ? null : detail });
  if (!ok) console.log('FAIL ' + name + (detail ? ' :: ' + JSON.stringify(detail).slice(0, 400) : ''));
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
async function evJSON(expression) {
  const v = await ev(expression);
  if (v === undefined || v === null) throw new Error('page returned null for ' + expression.slice(0, 120));
  return JSON.parse(v);
}
async function waitFor(expr, timeout = 20000, label = '') {
  const t0 = Date.now();
  let last;
  while (Date.now() - t0 < timeout) {
    try { const v = await ev(expr); if (v) return v; last = v; } catch (e) { last = String(e.message || e); }
    await sleep(220);
  }
  throw new Error('waitFor timeout: ' + (label || expr) + ' last=' + JSON.stringify(last).slice(0, 300));
}
async function shot(name) {
  const r = await send('Page.captureScreenshot', { format: 'png' });
  const file = path.join(SHOT_DIR, name + '.png');
  fs.writeFileSync(file, Buffer.from(r.data, 'base64'));
  shots.push({ name, file, bytes: fs.statSync(file).size });
}
const VIS = `(id) => {
  const el = document.getElementById(id);
  if (!el) return { exists: false };
  const r = el.getBoundingClientRect();
  const cs = getComputedStyle(el);
  return { exists: true, hidden: !!el.hidden, display: cs.display, visible: !el.hidden && cs.display !== 'none' && cs.visibility !== 'hidden' && r.height > 0, text: (el.innerText || '').trim().slice(0, 400), rect: { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height), right: Math.round(r.right), bottom: Math.round(r.bottom) } };
}`;

async function main() {
  // ---------- 1. 服务在线（mock 模式）
  const status = await (await fetch(BASE + '/api/status')).json();
  check('server_status_mock', status.backend && status.backend.mode === 'mock', status.backend && status.backend.mode);
  check('server_has_no_api_key', status.backend && status.backend.has_api_key === false, status.backend && status.backend.has_api_key);

  // ---------- 2. 启动 Edge headless（自动空闲调试端口）
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'labscoope-r877-'));
  const proc = spawn(EDGE, [
    '--headless=new', '--disable-gpu', '--no-sandbox', '--disable-extensions',
    '--no-first-run', '--no-default-browser-check', '--disable-background-networking',
    '--disable-component-update', '--disable-sync', '--mute-audio',
    '--remote-debugging-port=0', '--user-data-dir=' + profile, 'about:blank',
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
      if (msg.method === 'Log.entryAdded' && msg.params.entry.level === 'error') {
        const entry = msg.params.entry;
        const text = entry.text || '';
        // 故意用空 Key 点「测试连接」会拿到 400：浏览器把这次网络 400 记成 console error，属预期噪声。
        if (/Failed to load resource/.test(text) && /\/api\/settings\/test/.test(entry.url || '')) {
          expectedHttpNoise.push({ text, url: entry.url });
        } else {
          consoleErrors.push(text);
        }
      }
    };
    await send('Page.enable');
    await send('Runtime.enable');
    await send('Log.enable');

    // ================================================== 桌面 1440×900
    await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
    await send('Page.navigate', { url: BASE + '/' });
    await waitFor("document.readyState==='complete' && document.querySelectorAll('#sampleGrid .sample').length>0", 25000, 'page ready');
    await sleep(900);

    const vis = await evJSON(`JSON.stringify((() => { const vis = ${VIS}; return { start: vis('startGuide'), mock: vis('mockBanner'), honesty: vis('honestyBar'), status: vis('uxStartStatus'), modeLabel: vis('uxModeLabel'), steps: document.querySelectorAll('#startGuide .ux-step').length, stepTexts: [...document.querySelectorAll('#startGuide .ux-step')].map(e => e.innerText.replace(/\\s+/g,' ').trim()), bodyClass: document.body.className, tabCount: document.querySelectorAll('[role="tab"]').length }; })())`);

    check('d_start_guide_visible', vis.start.visible, vis.start.rect);
    check('d_start_steps_3', vis.steps === 3, vis.steps);
    check('d_start_step_texts', /接入视觉模型/.test(vis.stepTexts[0] || '') && /选样例或传图/.test(vis.stepTexts[1] || '') && /开始分析/.test(vis.stepTexts[2] || ''), vis.stepTexts);
    check('d_tab_count_9', vis.tabCount === 9, vis.tabCount);
    check('d_mock_banner_visible', vis.mock.visible && /演示模式（未配置 API Key）/.test(vis.mock.text) && /不是真实识别/.test(vis.mock.text), vis.mock.text);
    check('d_honesty_visible', vis.honesty.visible && /NO-GO/.test(vis.honesty.text) && /不得替代正式安全评估/.test(vis.honesty.text), vis.honesty.text);
    check('d_start_status_unconfigured', /还没接入视觉模型/.test(vis.status.text), vis.status.text);
    check('d_default_simple_mode', /ux-simple/.test(vis.bodyClass) && /简单模式/.test(vis.modeLabel.text), vis.bodyClass);
    await shot('1440_start');

    // 诚实边界可展开，失效场景 ≥4 条且带数字
    await ev(`document.querySelector('#honestyMore > summary').click()`);
    await sleep(320);
    const modes = await evJSON(`JSON.stringify((() => { const li = [...document.querySelectorAll('#honestyModes li')]; return { open: document.getElementById('honestyMore').open, count: li.length, texts: li.map(e => e.innerText.replace(/\\s+/g,' ').trim()), withNumber: li.filter(e => /\\d/.test(e.innerText)).length, stop: document.getElementById('honestyStop').innerText }; })())`);
    check('d_honesty_expandable', modes.open && modes.count >= 4, modes.count);
    check('d_failure_modes_have_numbers', modes.withNumber >= 4, modes.withNumber + '/' + modes.count);
    check('d_must_stop_lines', /停下来找人/.test(modes.stop), modes.stop);
    await ev(`document.getElementById('honestyBar').scrollIntoView({block:'start'})`);
    await sleep(320);
    await shot('1440_honesty');
    await ev(`window.scrollTo(0,0)`);

    // 「用推荐模型…直接去填」→ 模型设置预填 commandcode
    await ev(`document.getElementById('startUseRecommended').click()`);
    await waitFor("document.body.dataset.page==='settings'", 8000, 'settings page');
    await sleep(500);
    const st = await evJSON(`JSON.stringify({ provider: document.getElementById('setProvider').value, model: document.getElementById('setModel').value, base: document.getElementById('setBaseUrl').value, recCards: document.querySelectorAll('#modelRecCards .modelrec-card').length, caveat: document.getElementById('modelRecCaveat').innerText, tiers: [...document.querySelectorAll('#modelRecCards .tier')].map(e=>e.innerText), testPrimary: getComputedStyle(document.getElementById('testSettings')).backgroundColor })`);
    check('d_recommended_preset_filled', st.provider === 'commandcode' && /deepseek\/deepseek-v4\.1-flash/.test(st.model), st);
    check('d_modelrec_cards', st.recCards === 4 && /仅供参考/.test(st.caveat), st.recCards);
    check('d_modelrec_tiers', ['省钱 / 免费', '推荐 / 性价比', '最强 / 较贵'].every(t => st.tiers.includes(t)), st.tiers);
    check('d_test_button_primary', st.testPrimary !== 'rgba(0, 0, 0, 0)', st.testPrimary);
    await ev(`document.getElementById('modelRecBox').scrollIntoView({block:'start'})`);
    await sleep(300);
    await shot('1440_settings');

    // 空 Key 点「测试连接」→ 中文「原因 + 怎么办」，不出现技术堆栈
    await ev(`document.getElementById('setApiKey').value=''; document.getElementById('testSettings').click()`);
    await waitFor("document.getElementById('settingsMsg').innerText.length>4", 20000, 'settings error message');
    await sleep(300);
    const errMsg = await ev(`document.getElementById('settingsMsg').innerText.replace(/\\s+/g,' ').trim()`);
    check('d_error_human_readable', /怎么办/.test(errMsg) && /Key|密钥/.test(errMsg), errMsg.slice(0, 300));
    check('d_error_no_traceback', !/Traceback|ValueError|urllib|requests\./i.test(errMsg), errMsg.slice(0, 300));
    await ev(`document.getElementById('settingsMsg').scrollIntoView({block:'center'})`);
    await sleep(300);
    await shot('1440_error');

    // 跑一次真实分析（隔离副本 = mock 模式），验证结果卡人话 + 建议
    await ev(`document.getElementById('tab-result').click()`);
    await sleep(300);
    await ev(`document.querySelector('#sampleGrid .sample[data-sample="flammable_01"]').click()`);
    await waitFor("!!state.file", 15000, 'sample file');
    await ev(`document.getElementById('runBtn').click()`);
    await waitFor("!!state.report && !!state.report.report_id", 120000, 'analysis report');
    await sleep(700);
    const result = await evJSON(`JSON.stringify((() => {
      const risk = document.querySelector('#risks .risk');
      const expertHidden = [...document.querySelectorAll('#risks .expert-only')].every(e => getComputedStyle(e).display === 'none');
      const tech = document.getElementById('resultTechnical');
      return {
        page: document.body.dataset.page,
        mode: state.report.mode,
        sample: state.report.sample_id,
        h3: risk ? risk.querySelector('h3').innerText.replace(/\\s+/g,' ').trim() : '',
        what: risk && risk.querySelector('.ux-what') ? risk.querySelector('.ux-what').innerText.replace(/\\s+/g,' ').trim() : '',
        fixes: risk ? [...risk.querySelectorAll('.ux-fixes li')].map(e => e.innerText.trim()) : [],
        fixTitle: risk && risk.querySelector('.ux-fixes b') ? risk.querySelector('.ux-fixes b').innerText : '',
        evidence: risk ? (risk.innerHTML.includes('证据') ? 'kept' : 'missing') : 'missing',
        expertHiddenInSimple: expertHidden,
        techHiddenInSimple: !tech || tech.hidden || getComputedStyle(tech).display === 'none',
        mockBannerVisible: !document.getElementById('mockBanner').hidden,
        banner: document.getElementById('resultBanner').innerText.replace(/\\s+/g,' ').trim().slice(0, 200),
      };
    })())`);
    check('d_analysis_ran', !!result.sample && result.mode === 'mock', result.sample);
    check('d_risk_chinese_name', /易燃物靠近热源/.test(result.h3), result.h3);
    check('d_risk_one_liner', /是什么/.test(result.what) && result.what.length > 6, result.what);
    check('d_risk_fixes_2_to_4', result.fixes.length >= 2 && result.fixes.length <= 4, result.fixes);
    check('d_risk_fix_title', /整改建议/.test(result.fixTitle), result.fixTitle);
    check('d_evidence_kept', result.evidence === 'kept', result.evidence);
    check('d_simple_hides_technical', result.expertHiddenInSimple === true && result.techHiddenInSimple === true, { expert: result.expertHiddenInSimple, tech: result.techHiddenInSimple });
    check('d_mock_banner_after_report', result.mockBannerVisible === true, result.mockBannerVisible);
    check('d_result_banner_mock', /演示|模拟/.test(result.banner), result.banner);
    // 截图前收起「它什么时候会不准」并滚到第一张结果卡（桌面 focusResult 不自动滚）。
    await ev(`(() => { const d = document.getElementById('honestyMore'); if (d.open) d.open = false; const r = document.querySelector('#risks .risk'); if (r) r.scrollIntoView({block:'start'}); return true; })()`);
    await sleep(420);
    await shot('1440_result_simple');

    // 专家模式：技术字段全部展开
    await ev(`document.getElementById('uxModeToggle').click()`);
    await sleep(450);
    const expert = await evJSON(`JSON.stringify((() => {
      const tech = document.getElementById('resultTechnical');
      const shown = [...document.querySelectorAll('#risks .expert-only')].filter(e => getComputedStyle(e).display !== 'none').length;
      return { body: document.body.className, pressed: document.getElementById('uxModeToggle').getAttribute('aria-pressed'), label: document.getElementById('uxModeLabel').innerText, stored: localStorage.getItem('labscope.uxMode'), techVisible: !tech.hidden && getComputedStyle(tech).display !== 'none', expertShown: shown, h3: (document.querySelector('#risks .risk h3')||{}).innerText || '' };
    })())`);
    check('d_expert_toggle', /ux-expert/.test(expert.body) && expert.pressed === 'true' && /专家模式/.test(expert.label), expert);
    check('d_expert_persisted', expert.stored === 'expert', expert.stored);
    check('d_expert_shows_technical', expert.techVisible === true && expert.expertShown > 0, { tech: expert.techVisible, shown: expert.expertShown });
    await shot('1440_result_expert');

    // 错误码 → 人话映射（真实执行页面函数，覆盖 401/402/429/超时/JSON）
    const mapping = await evJSON(`JSON.stringify(['401','403','402','404','429','timeout','network','json_parse','missing_key','key_change_guard','internal'].map(c => { const p = uxErrorParts(Object.assign(new Error('raw english detail'), { code: c })); return { code: c, label: p.label, reason: p.reason, action: p.action }; }))`);
    const badMap = mapping.filter(m => !/[\u4e00-\u9fff]/.test(m.label + m.reason + m.action) || !m.action);
    check('d_error_map_chinese', badMap.length === 0, badMap);
    check('d_error_map_401', mapping.find(m => m.code === '401').label === '密钥不被接受', mapping.find(m => m.code === '401'));
    check('d_error_map_429', /限流/.test(mapping.find(m => m.code === '429').label), mapping.find(m => m.code === '429'));
    check('d_error_map_402', /额度/.test(mapping.find(m => m.code === '402').label), mapping.find(m => m.code === '402'));

    // ================================================== 手机 390×844
    await send('Emulation.setDeviceMetricsOverride', { width: 390, height: 844, deviceScaleFactor: 2, mobile: true });
    await send('Page.navigate', { url: BASE + '/' });
    await waitFor("document.readyState==='complete' && document.querySelectorAll('#sampleGrid .sample').length>0", 25000, 'mobile ready');
    await sleep(900);
    const mob = await evJSON(`JSON.stringify((() => {
      const vis = ${VIS};
      const guide = document.getElementById('startGuide').getBoundingClientRect();
      const mockBtn = document.querySelector('#mockBanner button').getBoundingClientRect();
      const steps = [...document.querySelectorAll('#startGuide .ux-step')].map(e => { const r = e.getBoundingClientRect(); return { w: Math.round(r.width), right: Math.round(r.right) }; });
      return {
        innerWidth: innerWidth, scrollWidth: document.documentElement.scrollWidth,
        bodyScrollWidth: document.body.scrollWidth,
        start: vis('startGuide'), mock: vis('mockBanner'), honesty: vis('honestyBar'),
        guideRight: Math.round(guide.right), steps, mockBtnRight: Math.round(mockBtn.right),
        bodyClass: document.body.className, stored: localStorage.getItem('labscope.uxMode'),
      };
    })())`);
    check('m_no_horizontal_overflow', mob.scrollWidth <= 391 && mob.bodyScrollWidth <= 391, { scrollWidth: mob.scrollWidth, body: mob.bodyScrollWidth });
    check('m_start_guide_visible', mob.start.visible, mob.start.rect);
    check('m_mock_banner_visible', mob.mock.visible && mob.mockBtnRight <= 391, { rect: mob.mock.rect, btnRight: mob.mockBtnRight });
    check('m_steps_in_viewport', mob.steps.length === 3 && mob.steps.every(s => s.right <= 391), mob.steps);
    check('m_simple_expert_persisted', /ux-expert/.test(mob.bodyClass) && mob.stored === 'expert', { body: mob.bodyClass, stored: mob.stored });
    await ev(`document.getElementById('uxModeToggle').click()`);
    await ev(`document.querySelector('#honestyMore > summary').click()`);
    await sleep(420);
    const mob2 = await evJSON(`JSON.stringify({ body: document.body.className, stored: localStorage.getItem('labscope.uxMode'), honestyOpen: document.getElementById('honestyMore').open, modes: document.querySelectorAll('#honestyModes li').length })`);
    check('m_toggle_back_to_simple', /ux-simple/.test(mob2.body) && mob2.stored === 'simple', mob2);
    check('m_honesty_expandable', mob2.honestyOpen && mob2.modes >= 4, mob2.modes);
    await ev(`document.getElementById('honestyBar').scrollIntoView({block:'start'})`);
    await sleep(320);
    await shot('390_honesty');
    // 收起失效场景、回顶部拍首屏（三步 + 诚实边界 + 黄条），再去设置页验证手机端报错。
    await ev(`(() => { document.getElementById('honestyMore').open = false; window.scrollTo(0,0); return true; })()`);
    await sleep(300);
    await shot('390_first');

    // 手机端错误提示同样是人话
    await ev(`document.getElementById('tab-settings').click()`);
    await sleep(500);
    await ev(`document.getElementById('setApiKey').value=''; document.getElementById('testSettings').click()`);
    await waitFor("document.getElementById('settingsMsg').innerText.length>4", 20000, 'mobile settings error');
    await sleep(300);
    const mErr = await evJSON(`JSON.stringify({ text: document.getElementById('settingsMsg').innerText.replace(/\\s+/g,' ').trim().slice(0, 300), scrollWidth: document.documentElement.scrollWidth, testBtn: (() => { const r = document.getElementById('testSettings').getBoundingClientRect(); return { w: Math.round(r.width), right: Math.round(r.right), h: Math.round(r.height) }; })() })`);
    check('m_error_human_readable', /怎么办/.test(mErr.text) && /Key|密钥/.test(mErr.text), mErr.text);
    check('m_error_no_overflow', mErr.scrollWidth <= 391, mErr.scrollWidth);
    check('m_test_button_reachable', mErr.testBtn.w >= 44 && mErr.testBtn.right <= 391, mErr.testBtn);
    await ev(`document.getElementById('settingsMsg').scrollIntoView({block:'center'})`);
    await sleep(300);
    await shot('390_error');

    // ================================================== 已配置（status=api）→ ✓ 已接入 + 可折叠
    // 隔离副本里写一份假 Key 的 llm_config（只用于让 /api/status 走 api 分支；不发起任何模型请求）。
    fs.writeFileSync(path.join(TMP_ROOT, 'configs', 'llm_config.json'), JSON.stringify({
      provider: 'commandcode',
      base_url: 'https://api.commandcode.ai/provider/v1',
      model: 'deepseek/deepseek-v4.1-flash',
      api_key: 'sk-r877-verify-placeholder-not-a-real-key',
      image_format: 'data_uri',
      override_env: true,
    }, null, 2), 'utf-8');
    await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
    await send('Page.navigate', { url: BASE + '/' });
    await waitFor("document.readyState==='complete' && document.querySelectorAll('#sampleGrid .sample').length>0", 25000, 'configured ready');
    await waitFor("document.getElementById('uxStartStatus').innerText.indexOf('已接入')>=0", 15000, 'configured status');
    await sleep(500);
    const cfg = await evJSON(`JSON.stringify((() => {
      const vis = ${VIS};
      return { status: vis('uxStartStatus'), statusText: document.getElementById('uxStartStatus').innerText,
        mock: vis('mockBanner'), collapseHidden: document.getElementById('startCollapse').hidden,
        collapseText: document.getElementById('startCollapse').innerText.trim(), collapsed: document.getElementById('startGuide').classList.contains('collapsed'),
        mode: (state.aiOverview && state.aiOverview.vision_model) ? 'overview-loaded' : 'n/a' };
    })())`);
    check('d_configured_status_api', /✓ 已接入：deepseek\/deepseek-v4\.1-flash/.test(cfg.statusText), cfg.statusText);
    check('d_configured_mock_banner_hidden', cfg.mock.visible === false, cfg.mock);
    check('d_configured_collapse_visible', cfg.collapseHidden === false && /收起三步/.test(cfg.collapseText), cfg);
    check('d_configured_not_collapsed_by_default', cfg.collapsed === false, cfg.collapsed);
    await ev(`document.getElementById('startCollapse').click()`);
    await sleep(350);
    const cfg2 = await evJSON(`JSON.stringify((() => {
      const steps = document.getElementById('startGuide').querySelector('.ux-steps');
      const cb = document.getElementById('startCollapse');
      const cr = cb.getBoundingClientRect();
      return { collapsed: document.getElementById('startGuide').classList.contains('collapsed'),
        stepsDisplay: getComputedStyle(steps).display, stored: localStorage.getItem('labscope.uxStartCollapsed'),
        btn: cb.innerText.trim(), btnDisplay: getComputedStyle(cb).display, btnRect: { w: Math.round(cr.width), right: Math.round(cr.right), h: Math.round(cr.height) },
        status: document.getElementById('uxStartStatus').innerText };
    })())`);
    check('d_configured_collapses_steps', cfg2.collapsed === true && cfg2.stepsDisplay === 'none' && /展开三步/.test(cfg2.btn), cfg2);
    check('d_configured_expand_btn_still_visible', cfg2.btnDisplay !== 'none' && cfg2.btnRect.w > 40 && cfg2.btnRect.h >= 30 && cfg2.btnRect.right <= 1441, cfg2.btnRect);
    check('d_configured_collapse_persisted', cfg2.stored === '1', cfg2.stored);
    check('d_configured_status_still_visible', /✓ 已接入：/.test(cfg2.status), cfg2.status);
    await shot('1440_configured_collapsed');
    // 刷新后保持折叠；再展开恢复三步。
    await send('Page.navigate', { url: BASE + '/' });
    await waitFor("document.readyState==='complete' && document.querySelectorAll('#sampleGrid .sample').length>0", 25000, 'configured reload');
    await waitFor("document.getElementById('uxStartStatus').innerText.indexOf('已接入')>=0", 15000, 'configured status after reload');
    await sleep(500);
    const cfg3 = await evJSON(`JSON.stringify({ collapsed: document.getElementById('startGuide').classList.contains('collapsed'), btn: document.getElementById('startCollapse').innerText.trim() })`);
    check('d_configured_collapse_survives_reload', cfg3.collapsed === true && /展开三步/.test(cfg3.btn), cfg3);
    await ev(`document.getElementById('startCollapse').click()`);
    await sleep(300);
    const cfg4 = await evJSON(`JSON.stringify({ collapsed: document.getElementById('startGuide').classList.contains('collapsed'), stored: localStorage.getItem('labscope.uxStartCollapsed'), steps: getComputedStyle(document.querySelector('#startGuide .ux-steps')).display })`);
    check('d_configured_expand_restores_steps', cfg4.collapsed === false && cfg4.stored === '0' && cfg4.steps !== 'none', cfg4);

    // ---------- 汇总
    check('no_page_js_errors', pageErrors.length === 0, pageErrors.slice(0, 3));
    check('no_console_errors', consoleErrors.length === 0, consoleErrors.slice(0, 3));

    const failed = checks.filter(c => !c.ok);
    const evidence = {
      ok: failed.length === 0,
      generated_at: new Date().toISOString(),
      base: BASE,
      browser: version.Browser,
      viewports: ['1440x900', '390x844'],
      checks_total: checks.length,
      checks_failed: failed.length,
      checks,
      screenshots: shots,
      page_errors: pageErrors,
      console_errors: consoleErrors,
      expected_http_noise: expectedHttpNoise,
    };
    fs.writeFileSync(OUT_JSON, JSON.stringify(evidence, null, 2), 'utf-8');
    console.log(JSON.stringify({
      ok: evidence.ok, checks: checks.length, failed: failed.length,
      failed_names: failed.map(c => c.name), screenshots: shots.length, out: OUT_JSON,
    }, null, 2));
    if (failed.length) process.exitCode = 1;
  } finally {
    try { if (ws) ws.close(); } catch (e) { /* ignore */ }
    try { proc.kill(); } catch (e) { /* ignore */ }
    await sleep(300);
    try { fs.rmSync(profile, { recursive: true, force: true }); } catch (e) { /* ignore */ }
  }
}

main().catch((err) => {
  const failed = checks.filter(c => !c.ok);
  try {
    fs.writeFileSync(OUT_JSON, JSON.stringify({
      ok: false, error: String((err && err.stack) || err), checks_total: checks.length,
      checks_failed: failed.length, checks, screenshots: shots, page_errors: pageErrors,
      console_errors: consoleErrors,
    }, null, 2), 'utf-8');
  } catch (e) { /* ignore */ }
  console.log(JSON.stringify({ ok: false, error: String((err && err.message) || err), failed: failed.map(c => c.name) }, null, 2));
  process.exit(1);
});
