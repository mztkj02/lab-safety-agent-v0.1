import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const root = 'D:\\XHHinfo\\projects\\lab-safety-agent-v0.1';
const uiUrl = 'file:///D:/XHHinfo/projects/lab-safety-agent-v0.1/ui/index.html';
const outDir = path.join(root, 'reports', 'fusion', 'gui_screenshot_review_assets');
const edge = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'labscope-gui-probe-'));
const port = 9462;
const proc = spawn(edge, ['--headless=new', '--disable-gpu', '--no-sandbox', '--disable-extensions', '--no-first-run', '--no-default-browser-check', '--disable-background-networking', `--remote-debugging-port=${port}`, `--user-data-dir=${profile}`, 'about:blank'], { stdio: 'ignore' });
const sleep = ms => new Promise(r => setTimeout(r, ms));
const out = { startedAt: new Date().toISOString(), checks: {} };

try {
  let ver;
  for (let i = 0; i < 40; i++) { try { const r = await fetch(`http://127.0.0.1:${port}/json/version`); if (r.ok) { ver = await r.json(); break; } } catch {} await sleep(250); }
  if (!ver) throw new Error('CDP not ready');
  out.browser = ver.Browser;
  const tab = await (await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: 'PUT' })).json();
  const ws = new WebSocket(tab.webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
  let id = 0; const pending = new Map();
  ws.onmessage = ev => { const m = JSON.parse(ev.data); if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); } };
  const send = (method, params = {}) => new Promise((resolve, reject) => {
    const i = ++id; const timer = setTimeout(() => { pending.delete(i); reject(new Error('timeout ' + method)); }, 20000);
    pending.set(i, m => { clearTimeout(timer); if (m.error) reject(new Error(method + ': ' + JSON.stringify(m.error))); else resolve(m); });
    ws.send(JSON.stringify({ id: i, method, params }));
  });
  await send('Page.enable'); await send('Runtime.enable');
  async function ev(expr) {
    const r = await send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true });
    if (r.result?.exceptionDetails) throw new Error('JS: ' + JSON.stringify(r.result.exceptionDetails).slice(0, 600));
    return r.result?.result?.value;
  }
  const j = async body => JSON.parse(await ev(`JSON.stringify((()=>{${body}})())`));
  const jexpr = async expr => JSON.parse(await ev(`JSON.stringify(${expr})`));
  async function key(k, code, vk) {
    await send('Input.dispatchKeyEvent', { type: 'rawKeyDown', key: k, code, windowsVirtualKeyCode: vk, nativeVirtualKeyCode: vk });
    await send('Input.dispatchKeyEvent', { type: 'keyUp', key: k, code, windowsVirtualKeyCode: vk, nativeVirtualKeyCode: vk });
    await sleep(220);
  }
  const tabKey = () => key('Tab', 'Tab', 9);
  const downKey = () => key('ArrowDown', 'ArrowDown', 40);
  const upKey = () => key('ArrowUp', 'ArrowUp', 38);
  const escKey = () => key('Escape', 'Escape', 27);
  async function click(x, y) {
    await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x, y });
    await send('Input.dispatchMouseEvent', { type: 'mousePressed', x, y, button: 'left', clickCount: 1 });
    await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x, y, button: 'left', clickCount: 1 });
    await sleep(450);
  }
  async function load(w, h, mobile) {
    await send('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 1, mobile });
    await send('Page.bringToFront');
    await send('Page.navigate', { url: uiUrl });
    for (let i = 0; i < 40; i++) {
      await sleep(250);
      try { const s = JSON.parse(await ev(`JSON.stringify({rs:document.readyState,sg:document.querySelectorAll('#sampleGrid > *').length})`)); if (s.rs === 'complete' && s.sg > 0) break; } catch {}
    }
    await sleep(1200);
  }
  const active = () => j(`
    const el=document.activeElement; if(!el||el===document.body) return {tag:'BODY',id:'',text:''};
    const r=el.getBoundingClientRect(); const cs=getComputedStyle(el);
    return {tag:el.tagName,id:el.id||'',cls:typeof el.className==='string'?el.className:'',text:(el.innerText||el.getAttribute('aria-label')||'').trim().replace(/\\s+/g,' ').slice(0,40),rect:{x:Math.round(r.x),y:Math.round(r.y),w:Math.round(r.width),h:Math.round(r.height)},outline:cs.outlineStyle+' '+cs.outlineWidth,scrollY:Math.round(window.scrollY),insideSidebar:!!el.closest('#sidebar'),insideDialog:!!el.closest('dialog')};
  `);
  async function shot(name) {
    const r = await send('Page.captureScreenshot', { format: 'png', fromSurface: true, captureBeyondViewport: false });
    if (!r.result?.data) throw new Error('capture failed');
    const f = path.join(outDir, name); fs.writeFileSync(f, Buffer.from(r.result.data, 'base64'));
    return { file: f, bytes: fs.statSync(f).size };
  }

  // ===== A. Desktop tablist keyboard + dialog focus containment =====
  await load(1440, 1000, false);
  const tabsBefore = await j(`return [...document.querySelectorAll('[role=tab]')].map(t=>({id:t.id,selected:t.getAttribute('aria-selected'),tabIndex:t.tabIndex,text:t.innerText.trim()}));`);
  await ev(`document.getElementById('tab-result').focus(); 'ok'`);
  const tabSteps = [{ step: 0, ...(await active()) }];
  for (let i = 1; i <= 4; i++) {
    if (i === 3) await upKey(); else await downKey();
    const a = await active();
    const state = await j(`return {selected:[...document.querySelectorAll('[role=tab]')].map(t=>t.getAttribute('aria-selected')==='true'?t.id:null).filter(Boolean), activePanels:[...document.querySelectorAll('[role=tabpanel]')].filter(p=>getComputedStyle(p).display!=='none').map(p=>p.id), h1:document.getElementById('pageTitle').innerText};`);
    tabSteps.push({ step: i, ...a, ...state });
  }
  out.checks.desktopTablist = { before: tabsBefore, steps: tabSteps, note: 'step1=ArrowDown, step2=ArrowDown, step3=ArrowUp, step4=ArrowDown' };

  await load(1440, 1000, false);
  await ev(`(()=>{const b=document.getElementById('advancedBtn').getBoundingClientRect(); return JSON.stringify({x:b.x+b.width/2,y:b.y+b.height/2});})()`);
  const ab = JSON.parse(await ev(`(()=>{const b=document.getElementById('advancedBtn').getBoundingClientRect(); return JSON.stringify({x:b.x+b.width/2,y:b.y+b.height/2});})()`));
  await click(ab.x, ab.y);
  const dlgFocus = [{ step: 0, ...(await active()) }];
  for (let i = 1; i <= 14; i++) { await tabKey(); dlgFocus.push({ step: i, ...(await active()) }); }
  const dlgState = await j(`return {openDialogs:document.querySelectorAll('dialog[open]').length, modalDialogs:[...document.querySelectorAll('dialog:modal')].map(d=>d.id)};`);
  out.checks.desktopDialogFocus = { steps: dlgFocus, state: dlgState };
  await escKey();

  // ===== B. Mobile geometry, shade click, drawer tab walk, panel-focus jump =====
  await load(390, 844, true);
  const geo = await j(`
    const R=el=>{const r=el.getBoundingClientRect();return {x:+r.x.toFixed(1),y:+r.y.toFixed(1),w:+r.width.toFixed(1),h:+r.height.toFixed(1),right:+r.right.toFixed(1),bottom:+r.bottom.toFixed(1)}};
    const parent=document.querySelector('.page-head > div'); const sub=document.getElementById('pageSub'); const h1=document.getElementById('pageTitle'); const btn=document.getElementById('latestBtn');
    const rg=document.createRange(); rg.selectNodeContents(sub); const rects=[...rg.getClientRects()].map(r=>({x:+r.x.toFixed(1),y:+r.y.toFixed(1),right:+r.right.toFixed(1),bottom:+r.bottom.toFixed(1)}));
    const cs=getComputedStyle(sub);
    const overlap=(a,b)=>!(a.right<=b.x||a.x>=b.right||a.bottom<=b.y||a.y>=b.bottom);
    return {parent:R(parent),parentScrollW:parent.scrollWidth,parentClientW:parent.clientWidth,h1:R(h1),h1ScrollW:h1.scrollWidth,h1ClientW:h1.clientWidth,sub:R(sub),subScrollW:sub.scrollWidth,subClientW:sub.clientWidth,subMarginRight:cs.marginRight,subWhiteSpace:cs.whiteSpace,textRects:rects,latestBtn:R(btn),textOverlapsLatestButton:rects.some(r=>overlap(r,{x:+btn.getBoundingClientRect().x,y:+btn.getBoundingClientRect().y,right:+btn.getBoundingClientRect().right,bottom:+btn.getBoundingClientRect().bottom})),docScrollW:document.documentElement.scrollWidth,innerW:innerWidth};
  `);
  out.checks.mobileHeadGeometry = geo;

  // real click nav toggle
  const nt = JSON.parse(await ev(`(()=>{const b=document.getElementById('navToggle').getBoundingClientRect(); return JSON.stringify({x:b.x+b.width/2,y:b.y+b.height/2});})()`));
  const navBefore = await j(`const n=document.getElementById('navToggle'),s=document.getElementById('sidebar'),cs=getComputedStyle(s); return {ariaExpanded:n.getAttribute('aria-expanded'),sidebarVisibility:cs.visibility,sidebarTransform:cs.transform,activeId:document.activeElement?.id||''};`);
  await click(nt.x, nt.y);
  const navOpen = await j(`const n=document.getElementById('navToggle'),s=document.getElementById('sidebar'),cs=getComputedStyle(s); const pts=[[300,400],[240,100],[300,800],[220,400]].map(([x,y])=>{const e=document.elementFromPoint(x,y); return {x,y,el:e?e.tagName+'#'+(e.id||'')+'.'+(typeof e.className==='string'?e.className:''):null}}); const sh=document.getElementById('shade'); return {ariaExpanded:n.getAttribute('aria-expanded'),sidebarVisibility:cs.visibility,sidebarTransform:cs.transform,activeId:document.activeElement?.id||'',hitTest:pts,shade:{hidden:sh.hidden,rect:(()=>{const r=sh.getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height}})(),zIndex:getComputedStyle(sh).zIndex},sidebarZIndex:getComputedStyle(s).zIndex};`);
  await click(300, 400);
  const navAfterOutsideClick = await j(`const n=document.getElementById('navToggle'),s=document.getElementById('sidebar'),cs=getComputedStyle(s); return {ariaExpanded:n.getAttribute('aria-expanded'),sidebarVisibility:cs.visibility,sidebarTransform:cs.transform,activeId:document.activeElement?.id||'',activeTag:document.activeElement?.tagName||''};`);
  out.checks.mobileDrawerClickOutside = { before: navBefore, open: navOpen, afterOutsideClick: navAfterOutsideClick };

  // drawer tab walk
  await load(390, 844, true);
  const nt2 = JSON.parse(await ev(`(()=>{const b=document.getElementById('navToggle').getBoundingClientRect(); return JSON.stringify({x:b.x+b.width/2,y:b.y+b.height/2});})()`));
  await click(nt2.x, nt2.y);
  const drawerTabs = [{ step: 0, ...(await active()) }];
  for (let i = 1; i <= 12; i++) { await tabKey(); drawerTabs.push({ step: i, ...(await active()) }); }
  const drawerStillOpen = await j(`const s=document.getElementById('sidebar'); const cs=getComputedStyle(s); return {visibility:cs.visibility,ariaExpanded:document.getElementById('navToggle').getAttribute('aria-expanded')};`);
  out.checks.mobileDrawerFocusWalk = { steps: drawerTabs, drawerStillOpen };
  await escKey();

  // panel focus jump on mobile
  await load(390, 844, true);
  await ev(`(()=>{if(document.activeElement&&document.activeElement.blur)document.activeElement.blur();window.scrollTo(0,0);return true;})()`);
  const jump = [{ step: 0, ...(await active()) }];
  for (let i = 1; i <= 4; i++) { await tabKey(); jump.push({ step: i, ...(await active()) }); }
  const pFocus = await active();
  const noRingShot = await shot('mobile_390x844_focus_04_panel_scrolled.png');
  const jumpState = await j(`return {scrollY:Math.round(window.scrollY),panelOutline:getComputedStyle(document.getElementById('panel-result')).outlineStyle+' '+getComputedStyle(document.getElementById('panel-result')).outlineWidth,viewport:{w:innerWidth,h:innerHeight},docScrollW:document.documentElement.scrollWidth};`);
  out.checks.mobilePanelFocusJump = { steps: jump, state: jumpState, shot: noRingShot };
  await escKey();
  await ev(`window.scrollTo(0,0)`); await sleep(150);

  // desktop panel focus: confirm screenshot identical to default and outline none
  await load(1440, 1000, false);
  await ev(`(()=>{if(document.activeElement&&document.activeElement.blur)document.activeElement.blur();window.scrollTo(0,0);return true;})()`);
  for (let i = 1; i <= 5; i++) await tabKey();
  const deskPanel = { active: await active(), state: await j(`const p=document.getElementById('panel-result'); const cs=getComputedStyle(p); return {outline:cs.outlineStyle+' '+cs.outlineWidth+' '+cs.outlineColor,boxShadow:cs.boxShadow,scrollY:Math.round(window.scrollY),tabIndex:p.tabIndex};`) };
  out.checks.desktopPanelFocus = deskPanel;

  out.finishedAt = new Date().toISOString();
  fs.writeFileSync(path.join(outDir, 'probe_metrics.json'), JSON.stringify(out, null, 2));
  console.log(JSON.stringify(out, null, 2));
  ws.close();
} catch (e) {
  out.error = String(e && e.stack || e);
  fs.writeFileSync(path.join(outDir, 'probe_metrics.json'), JSON.stringify(out, null, 2));
  console.error('PROBE_FAILED', out.error);
  process.exitCode = 1;
} finally {
  try { proc.kill(); } catch {}
  await sleep(300);
  try { fs.rmSync(profile, { recursive: true, force: true }); } catch {}
}
