import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const edge = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const userDir = fs.mkdtempSync(path.join(os.tmpdir(), 'edge-cdp-'));
const port = 9333;
const proc = spawn(edge, ['--headless', '--disable-gpu', '--no-sandbox', `--remote-debugging-port=${port}`, `--user-data-dir=${userDir}`, 'about:blank'], { stdio: 'ignore' });
const sleep = ms => new Promise(r => setTimeout(r, ms));
await sleep(2500);
const url = 'file:///D:/XHHinfo/projects/lab-safety-agent-v0.1/ui/index.html';
let tab;
try {
  const r = await fetch(`http://127.0.0.1:${port}/json/new?${encodeURIComponent(url)}`, { method: 'PUT' });
  tab = await r.json();
} catch (e) {
  console.log('new tab failed', String(e)); process.exit();
}
const ws = new WebSocket(tab.webSocketDebuggerUrl);
let id = 0; const pending = new Map();
ws.onmessage = ev => { const m = JSON.parse(ev.data); if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); } };
await new Promise(res => ws.onopen = res);
function send(method, params={}) { return new Promise(resolve => { const i=++id; pending.set(i, resolve); ws.send(JSON.stringify({id:i, method, params})); }); }
await send('Emulation.setDeviceMetricsOverride', { width:390, height:844, deviceScaleFactor:1, mobile:true });
await send('Page.reload', { ignoreCache:true });
await sleep(2500);
const res = await send('Runtime.evaluate', { returnByValue:true, expression:`JSON.stringify({iw:innerWidth, innerHeight:innerHeight, sw:document.documentElement.scrollWidth, bsw:document.body.scrollWidth, over:[...document.querySelectorAll("body *")].filter(e=>e.getBoundingClientRect().right>innerWidth+1).slice(0,15).map(e=>e.tagName+"."+String(e.className||"")+":"+Math.round(e.getBoundingClientRect().right)), inner:[...document.querySelectorAll("body *")].filter(e=>e.scrollWidth>e.clientWidth+1).slice(0,15).map(e=>e.tagName+"."+String(e.className||"")+":"+e.scrollWidth+">"+e.clientWidth)})` });
console.log(res.result?.result?.value || JSON.stringify(res));
ws.close(); proc.kill();
