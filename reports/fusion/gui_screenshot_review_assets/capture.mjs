import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const root = 'D:\\XHHinfo\\projects\\lab-safety-agent-v0.1';
const uiUrl = 'file:///D:/XHHinfo/projects/lab-safety-agent-v0.1/ui/index.html';
const outDir = path.join(root, 'reports', 'fusion', 'gui_screenshot_review_assets');
fs.mkdirSync(outDir, { recursive: true });
const edge = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'labscope-gui-review-'));
const port = 9461;
const proc = spawn(edge, [
  '--headless=new', '--disable-gpu', '--no-sandbox', '--disable-extensions',
  '--no-first-run', '--no-default-browser-check', '--disable-background-networking',
  `--remote-debugging-port=${port}`, `--user-data-dir=${profile}`, 'about:blank'
], { stdio: 'ignore' });
const sleep = ms => new Promise(r => setTimeout(r, ms));

async function waitFor(url, tries = 40) {
  for (let i = 0; i < tries; i++) {
    try { const r = await fetch(url); if (r.ok) return r; } catch {}
    await sleep(250);
  }
  throw new Error('CDP endpoint not ready: ' + url);
}

const evidence = {
  startedAt: new Date().toISOString(),
  repo: root,
  uiUrl,
  edge,
  engine: {},
  screenshots: [],
  runs: [],
  console: [],
  requestFailures: [],
};

try {
  const ver = await (await waitFor(`http://127.0.0.1:${port}/json/version`)).json();
  evidence.engine = { browser: ver.Browser, protocolVersion: ver['Protocol-Version'], userAgent: ver['User-Agent'] };
  const tab = await (await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: 'PUT' })).json();
  const ws = new WebSocket(tab.webSocketDebuggerUrl);
  let wsError = null;
  ws.onerror = e => { wsError = String(e.message || e); };
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
  const pending = new Map();
  let nextId = 0;
  ws.onmessage = ev => {
    const m = JSON.parse(ev.data);
    if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); return; }
    if (m.method === 'Runtime.consoleAPICalled') {
      const text = (m.params.args || []).map(a => a.value !== undefined ? String(a.value) : (a.description || a.type)).join(' ');
      if (!/favicon/i.test(text)) evidence.console.push({ type: m.params.type, text: text.slice(0, 400) });
    }
    if (m.method === 'Runtime.exceptionThrown') {
      const d = m.params.exceptionDetails || {};
      evidence.console.push({ type: 'exception', text: String(d.exception?.description || d.text || '').slice(0, 500) });
    }
    if (m.method === 'Network.loadingFailed') {
      evidence.requestFailures.push({ url: m.params.requestId, errorText: m.params.errorText, type: m.params.type });
    }
  };
  const send = (method, params = {}) => new Promise((resolve, reject) => {
    const i = ++nextId;
    const timer = setTimeout(() => { pending.delete(i); reject(new Error('CDP timeout: ' + method)); }, 20000);
    pending.set(i, m => { clearTimeout(timer); if (m.error) reject(new Error(method + ': ' + JSON.stringify(m.error))); else resolve(m); });
    ws.send(JSON.stringify({ id: i, method, params }));
  });
  await send('Page.enable');
  await send('Runtime.enable');
  await send('Network.enable');
  await send('Log.enable').catch(() => {});

  async function evalValue(expression) {
    const r = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
    if (r.result?.exceptionDetails) throw new Error('JS exception: ' + JSON.stringify(r.result.exceptionDetails).slice(0, 800));
    return r.result?.result?.value;
  }
  async function evalJson(fnBody) {
    const raw = await evalValue(`JSON.stringify((()=>{${fnBody}})())`);
    if (raw === undefined) throw new Error('evalJson returned undefined for body: ' + fnBody.slice(0, 120));
    return JSON.parse(raw);
  }
  async function evalExprJson(expr) {
    const raw = await evalValue(`JSON.stringify(${expr})`);
    if (raw === undefined) throw new Error('evalExprJson returned undefined for expr: ' + expr.slice(0, 120));
    return JSON.parse(raw);
  }
  const pngSize = file => {
    const b = fs.readFileSync(file);
    return { width: b.readUInt32BE(16), height: b.readUInt32BE(20), bytes: b.length };
  };
  async function screenshot(name, { fullPage = false } = {}) {
    let params = { format: 'png', fromSurface: true, captureBeyondViewport: !!fullPage };
    if (fullPage) {
      const lm = await send('Page.getLayoutMetrics');
      const w = Math.ceil(lm.result.cssContentSize.width);
      const h = Math.ceil(lm.result.cssContentSize.height);
      params.clip = { x: 0, y: 0, width: w, height: h, scale: 1 };
    }
    const r = await send('Page.captureScreenshot', params);
    if (!r.result?.data) throw new Error('captureScreenshot failed: ' + JSON.stringify(r).slice(0, 500));
    const file = path.join(outDir, name);
    fs.writeFileSync(file, Buffer.from(r.result.data, 'base64'));
    const info = { name, file, fullPage, ...pngSize(file) };
    evidence.screenshots.push(info);
    return info;
  }

  const collectBody = `
    const iw = window.innerWidth, ih = window.innerHeight;
    const de = document.documentElement, bd = document.body;
    const vis = el => {
      const cs = getComputedStyle(el); const r = el.getBoundingClientRect();
      return cs.display !== 'none' && cs.visibility !== 'hidden' && parseFloat(cs.opacity || '1') > 0 && (r.width > 0 || r.height > 0);
    };
    const nm = el => {
      let s = el.tagName.toLowerCase();
      if (el.id) s += '#' + el.id;
      if (el.classList && el.classList.length) s += '.' + [...el.classList].slice(0, 4).join('.');
      return s;
    };
    const pathOf = el => {
      const parts = [];
      for (let n = el; n && n.nodeType === 1 && parts.length < 5; n = n.parentElement) parts.unshift(nm(n));
      return parts.join(' > ');
    };
    const rnd = n => Math.round(n * 10) / 10;
    const rectOf = el => { const r = el.getBoundingClientRect(); return { x: rnd(r.x), y: rnd(r.y), w: rnd(r.width), h: rnd(r.height), right: rnd(r.right), bottom: rnd(r.bottom) }; };
    const all = [...document.querySelectorAll('body *')].filter(vis);
    const overRight = all.filter(el => { const r = el.getBoundingClientRect(); return r.right > iw + 0.5; }).slice(0, 40).map(el => ({ el: nm(el), path: pathOf(el), rect: rectOf(el), text: (el.innerText || '').trim().replace(/\\s+/g, ' ').slice(0, 60) }));
    const overLeft = all.filter(el => { const r = el.getBoundingClientRect(); return r.left < -0.5; }).slice(0, 40).map(el => ({ el: nm(el), path: pathOf(el), rect: rectOf(el), text: (el.innerText || '').trim().replace(/\\s+/g, ' ').slice(0, 60) }));
    const clipped = [];
    for (const el of all) {
      if (el.closest('.visually-hidden') || el.classList.contains('visually-hidden')) continue;
      if (el.scrollWidth > el.clientWidth + 1 && el.clientWidth > 0) {
        const cs = getComputedStyle(el);
        const txt = (el.innerText || el.textContent || '').trim().replace(/\\s+/g, ' ').slice(0, 80);
        clipped.push({ el: nm(el), path: pathOf(el), sw: el.scrollWidth, cw: el.clientWidth, sh: el.scrollHeight, ch: el.clientHeight, overflowX: cs.overflowX, overflowY: cs.overflowY, whiteSpace: cs.whiteSpace, textOverflow: cs.textOverflow, text: txt, rect: rectOf(el) });
      }
    }
    const controls = [];
    for (const el of all) {
      if (!el.matches('button, a[href], select, input:not([type="hidden"]), textarea, [role="button"], [role="tab"], [tabindex]:not([tabindex="-1"])')) continue;
      if (el.closest('[hidden]')) continue;
      const r = el.getBoundingClientRect(); const cs = getComputedStyle(el);
      const cx = Math.min(Math.max(r.left + r.width / 2, 0), iw - 1);
      const cy = Math.min(Math.max(r.top + r.height / 2, 0), ih - 1);
      const inView = r.top < ih && r.bottom > 0 && r.left < iw && r.right > 0;
      let hit = null;
      if (inView) {
        const h = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
        if (h) hit = { el: nm(h), self: h === el || el.contains(h) };
      }
      const txt = (el.innerText || el.getAttribute('aria-label') || el.getAttribute('title') || '').trim().replace(/\\s+/g, ' ').slice(0, 70);
      controls.push({ el: nm(el), role: el.getAttribute('role'), text: txt, ariaLabel: el.getAttribute('aria-label') || '', rect: rectOf(el), display: cs.display, fontSize: cs.fontSize, color: cs.color, bg: cs.backgroundColor, opacity: cs.opacity, inView, hit, scrollW: el.scrollWidth, clientW: el.clientWidth, disabled: !!el.disabled, tabIndex: el.tabIndex });
    }
    const focusables = controls.filter(c => c.tabIndex >= 0 && !c.disabled);
    return {
      title: document.title,
      dart: { iw, ih, dpr: window.devicePixelRatio, innerW: iw, innerH: ih },
      doc: { sw: de.scrollWidth, sh: de.scrollHeight, cw: de.clientWidth, ch: de.clientHeight, bsw: bd.scrollWidth, bsh: bd.scrollHeight },
      scroll: { x: window.scrollX, y: window.scrollY },
      overRight, overLeft, clipped,
      controls, focusablesCount: focusables.length,
      bottomAtFirstScreen: { docBottom: rnd(de.scrollHeight), viewportBottom: ih },
      active: { tag: document.activeElement?.tagName, id: document.activeElement?.id || '' },
      sampleGridChildren: document.querySelectorAll('#sampleGrid > *').length,
      bodyClasses: document.body.className,
      sidebar: (() => { const s = document.getElementById('sidebar'); if (!s) return null; const cs = getComputedStyle(s); return { class: s.className, ariaHidden: s.getAttribute('aria-hidden'), display: cs.display, visibility: cs.visibility, transform: cs.transform, rect: rectOf(s), position: cs.position }; })(),
      pageText: (document.querySelector('main')?.innerText || '').replace(/\\s+/g, ' ').slice(0, 700)
    };
  `;
  const collect = () => evalJson(collectBody);

  const activeInfoBody = `
    const el = document.activeElement;
    if (!el || el === document.body) return { tag: 'BODY', id: '', text: '' };
    const cs = getComputedStyle(el); const r = el.getBoundingClientRect();
    return { tag: el.tagName, id: el.id || '', cls: typeof el.className === 'string' ? el.className : '', text: (el.innerText || el.getAttribute('aria-label') || '').trim().replace(/\\s+/g, ' ').slice(0, 70), rect: { x: r.x, y: r.y, w: r.width, h: r.height }, outline: cs.outlineStyle + ' ' + cs.outlineWidth + ' ' + cs.outlineColor, outlineOffset: cs.outlineOffset, boxShadow: cs.boxShadow, border: cs.border, bg: cs.backgroundColor, color: cs.color };
  `;
  const activeInfo = () => evalJson(activeInfoBody);

  async function pressTab() {
    await send('Input.dispatchKeyEvent', { type: 'rawKeyDown', key: 'Tab', code: 'Tab', windowsVirtualKeyCode: 9, nativeVirtualKeyCode: 9 });
    await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Tab', code: 'Tab', windowsVirtualKeyCode: 9, nativeVirtualKeyCode: 9 });
    await sleep(180);
  }
  async function mouseClickAt(x, y, button = 'left') {
    await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x, y });
    await send('Input.dispatchMouseEvent', { type: 'mousePressed', x, y, button, clickCount: 1 });
    await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x, y, button, clickCount: 1 });
  }

  async function loadViewport(label, width, height, mobile) {
    await send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile });
    await send('Page.bringToFront');
    await send('Page.navigate', { url: uiUrl });
    // wait for document ready + UI init (sample cards rendered) or timeout
    let ready = false;
    for (let i = 0; i < 40; i++) {
      await sleep(250);
      try {
        const st = await evalValue(`JSON.stringify({rs:document.readyState, sg:document.querySelectorAll('#sampleGrid > *').length, srv:document.getElementById('serverStatus')?.innerText||''})`);
        const o = JSON.parse(st);
        if (o.rs === 'complete' && o.sg > 0) { ready = true; break; }
      } catch {}
    }
    await sleep(1500);
    return ready;
  }

  // ---------- Desktop 1440x1000 ----------
  const desktopReady = await loadViewport('desktop', 1440, 1000, false);
  const desk = await collect();
  const dFirst = await screenshot('desktop_1440x1000_firstscreen.png');
  const dFull = await screenshot('desktop_1440x1000_fullpage.png', { fullPage: true });
  evidence.runs.push({ viewport: 'desktop', width: 1440, height: 1000, ready: desktopReady, first: dFirst, full: dFull, metrics: desk });

  // keyboard focus walk on desktop
  const deskFocus = { steps: [], shots: [] };
  await evalValue(`(()=>{ if(document.activeElement && document.activeElement.blur) document.activeElement.blur(); window.scrollTo(0,0); return true; })()`);
  const initialFocus = await activeInfo();
  deskFocus.initial = initialFocus;
  for (let i = 1; i <= 16; i++) {
    await pressTab();
    const info = await activeInfo();
    deskFocus.steps.push({ step: i, ...info });
    if (i <= 6) {
      const s = await screenshot(`desktop_focus_${String(i).padStart(2, '0')}.png`);
      deskFocus.shots.push({ step: i, id: info.id, tag: info.tag, file: s.file });
    }
  }
  evidence.runs.push({ viewport: 'desktop-focus', ...deskFocus });

  // ---------- Mobile 390x844 ----------
  const mobileReady = await loadViewport('mobile', 390, 844, true);
  const mob = await collect();
  const mFirst = await screenshot('mobile_390x844_firstscreen.png');
  const mFull = await screenshot('mobile_390x844_fullpage.png', { fullPage: true });
  evidence.runs.push({ viewport: 'mobile', width: 390, height: 844, ready: mobileReady, first: mFirst, full: mFull, metrics: mob });

  // mobile keyboard focus walk (first 10)
  const mobFocus = { steps: [], shots: [] };
  await evalValue(`(()=>{ if(document.activeElement && document.activeElement.blur) document.activeElement.blur(); window.scrollTo(0,0); return true; })()`);
  mobFocus.initial = await activeInfo();
  for (let i = 1; i <= 10; i++) {
    await pressTab();
    const info = await activeInfo();
    mobFocus.steps.push({ step: i, ...info });
    if (i <= 3) {
      const s = await screenshot(`mobile_focus_${String(i).padStart(2, '0')}.png`);
      mobFocus.shots.push({ step: i, id: info.id, tag: info.tag, file: s.file });
    }
  }
  evidence.runs.push({ viewport: 'mobile-focus', ...mobFocus });

  // Reload mobile default, then real pointer click on navToggle to inspect drawer.
  await loadViewport('mobile', 390, 844, true);
  const beforeNav = await collect();
  const navBtn = beforeNav.controls.find(c => c.el.startsWith('button#navToggle'));
  const mobNav = { before: navBtn || null };
  if (navBtn) {
    await mouseClickAt(navBtn.rect.x + navBtn.rect.w / 2, navBtn.rect.y + navBtn.rect.h / 2);
    await sleep(800);
    const openState = await collect();
    mobNav.afterOpen = { sidebar: openState.sidebar, overRight: openState.overRight, clipped: openState.clipped, doc: openState.doc, bodyClasses: openState.bodyClasses, active: openState.active, controls: openState.controls, focusablesCount: openState.focusablesCount };
    mobNav.openShot = await screenshot('mobile_390x844_sidebar_open.png');
    // Escape to close if supported, then check state
    await send('Input.dispatchKeyEvent', { type: 'rawKeyDown', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27, nativeVirtualKeyCode: 27 });
    await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27, nativeVirtualKeyCode: 27 });
    await sleep(600);
    const afterEsc = await collect();
    mobNav.afterEscape = { sidebar: afterEsc.sidebar, bodyClasses: afterEsc.bodyClasses, active: afterEsc.active };
  }
  evidence.runs.push({ viewport: 'mobile-nav', ...mobNav });

  // Desktop: real pointer click on advanced settings, capture dialog layering/label visibility.
  await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 1000, deviceScaleFactor: 1, mobile: false });
  await loadViewport('desktop', 1440, 1000, false);
  const beforeAdv = await collect();
  const advBtn = beforeAdv.controls.find(c => c.el.startsWith('button#advancedBtn'));
  const deskDialog = { before: advBtn || null };
  if (advBtn) {
    await mouseClickAt(advBtn.rect.x + advBtn.rect.w / 2, advBtn.rect.y + advBtn.rect.h / 2);
    await sleep(700);
    deskDialog.afterOpen = await evalExprJson(`(() => {
      const allVisibleDialogs = [...document.querySelectorAll('dialog[open], [role="dialog"]')].filter(e => { const r=e.getBoundingClientRect(); const cs=getComputedStyle(e); return r.width>0 && r.height>0 && cs.display!=='none' && cs.visibility!=='hidden'; });
      const out = allVisibleDialogs.map(d => { const r=d.getBoundingClientRect(); const cs=getComputedStyle(d); return { el: d.tagName+'#'+d.id+'.'+d.className, rect:{x:r.x,y:r.y,w:r.width,h:r.height,right:r.right,bottom:r.bottom}, position: cs.position, zIndex: cs.zIndex, text: (d.innerText||'').replace(/\\s+/g,' ').slice(0,300), overflows: r.left < -0.5 || r.right > innerWidth+0.5 || r.top < -0.5 || r.bottom > innerHeight+0.5 }; });
      const active = document.activeElement;
      return { dialogs: out, active: { tag: active?.tagName, id: active?.id, text: (active?.innerText||active?.getAttribute?.('aria-label')||'').trim().slice(0,50) }, bodyClass: document.body.className };
    })()`);
    deskDialog.openShot = await screenshot('desktop_1440x1000_advanced_open.png');
    // close with Escape
    await send('Input.dispatchKeyEvent', { type: 'rawKeyDown', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27, nativeVirtualKeyCode: 27 });
    await send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27, nativeVirtualKeyCode: 27 });
    await sleep(500);
    deskDialog.afterEscape = await evalExprJson(`({dialogsOpen:document.querySelectorAll('dialog[open]').length, bodyClass:document.body.className, active:{tag:document.activeElement?.tagName,id:document.activeElement?.id}})`);
  }
  evidence.runs.push({ viewport: 'desktop-advanced', ...deskDialog });

  // Mobile: open advanced settings and inspect dialog fit.
  await loadViewport('mobile', 390, 844, true);
  const beforeMAdv = await collect();
  const mAdvBtn = beforeMAdv.controls.find(c => c.el.startsWith('button#advancedBtn'));
  const mobDialog = { before: mAdvBtn || null };
  if (mAdvBtn) {
    await mouseClickAt(mAdvBtn.rect.x + mAdvBtn.rect.w / 2, mAdvBtn.rect.y + mAdvBtn.rect.h / 2);
    await sleep(700);
    mobDialog.afterOpen = await evalExprJson(`(() => {
      const allVisibleDialogs = [...document.querySelectorAll('dialog[open], [role="dialog"]')].filter(e => { const r=e.getBoundingClientRect(); const cs=getComputedStyle(e); return r.width>0 && r.height>0 && cs.display!=='none' && cs.visibility!=='hidden'; });
      const out = allVisibleDialogs.map(d => { const r=d.getBoundingClientRect(); const cs=getComputedStyle(d); return { el: d.tagName+'#'+d.id+'.'+d.className, rect:{x:r.x,y:r.y,w:r.width,h:r.height,right:r.right,bottom:r.bottom}, position: cs.position, zIndex: cs.zIndex, overflowY: cs.overflowY, scrollH: d.scrollHeight, clientH: d.clientHeight, overflows: r.left < -0.5 || r.right > innerWidth+0.5 || r.top < -0.5 || r.bottom > innerHeight+0.5 }; });
      const active = document.activeElement;
      return { dialogs: out, active: { tag: active?.tagName, id: active?.id, text: (active?.innerText||active?.getAttribute?.('aria-label')||'').trim().slice(0,50) }, bodyClass: document.body.className };
    })()`);
    mobDialog.openShot = await screenshot('mobile_390x844_advanced_open.png');
  }
  evidence.runs.push({ viewport: 'mobile-advanced', ...mobDialog });

  evidence.console = evidence.console.slice(0, 30);
  evidence.finishedAt = new Date().toISOString();
  fs.writeFileSync(path.join(outDir, 'capture_metrics.json'), JSON.stringify(evidence, null, 2));
  console.log(JSON.stringify({
    ok: true,
    outDir,
    metrics: path.join(outDir, 'capture_metrics.json'),
    shots: evidence.screenshots.map(s => `${s.name} ${s.width}x${s.height} ${s.bytes}B`),
    desktop: { doc: desk.doc, overRight: desk.overRight.length, overLeft: desk.overLeft.length, clipped: desk.clipped },
    mobile: { doc: mob.doc, overRight: mob.overRight.length, overLeft: mob.overLeft.length, clipped: mob.clipped },
    focusDesktop: deskFocus.steps.map(s => `${s.step}:${s.tag}#${s.id}`),
    focusMobile: mobFocus.steps.map(s => `${s.step}:${s.tag}#${s.id}`),
    navAfterOpen: mobNav.afterOpen ? { sidebar: mobNav.afterOpen.sidebar, active: mobNav.afterOpen.active } : null,
    navAfterEscape: mobNav.afterEscape || null,
    deskDialogAfterOpen: deskDialog.afterOpen || null,
    deskDialogAfterEscape: deskDialog.afterEscape || null,
    mobDialogAfterOpen: mobDialog.afterOpen || null,
    console: evidence.console,
  }, null, 2));
  ws.close();
} catch (e) {
  evidence.error = String(e && e.stack || e);
  fs.writeFileSync(path.join(outDir, 'capture_metrics.json'), JSON.stringify(evidence, null, 2));
  console.error('CAPTURE_FAILED', evidence.error);
  process.exitCode = 1;
} finally {
  try { proc.kill(); } catch {}
  await sleep(400);
  try { fs.rmSync(profile, { recursive: true, force: true }); } catch {}
}
