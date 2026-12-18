import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const root='D:\\XHHinfo\\projects\\lab-safety-agent-v0.1';
const outDir=root+'\\reports\\fusion';
const edge='C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const profile=fs.mkdtempSync(path.join(os.tmpdir(),'labscope-visual-'));
const port=9447;
const proc=spawn(edge,['--headless','--disable-gpu','--no-sandbox',`--remote-debugging-port=${port}`,`--user-data-dir=${profile}`,'about:blank'],{stdio:'ignore'});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
await sleep(2000);
const tab=await (await fetch(`http://127.0.0.1:${port}/json/new?${encodeURIComponent('file:///' + root.replace(/\\/g,'/') + '/ui/index.html')}`,{method:'PUT'})).json();
const ws=new WebSocket(tab.webSocketDebuggerUrl); const pending=new Map(); let id=0;
ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.id&&pending.has(m.id)){pending.get(m.id)(m);pending.delete(m.id)}};
await new Promise(r=>ws.onopen=r);
const send=(method,params={})=>new Promise(resolve=>{const i=++id;pending.set(i,resolve);ws.send(JSON.stringify({id:i,method,params}))});
const results=[];
for(const [name,width,height,mobile] of [['desktop',1440,1000,false],['mobile',390,844,true]]){
 await send('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile});
 await send('Page.reload',{ignoreCache:true}); await sleep(1500);
 const measure=await send('Runtime.evaluate',{returnByValue:true,expression:`JSON.stringify({iw:innerWidth,ih:innerHeight,sw:document.documentElement.scrollWidth,sh:document.documentElement.scrollHeight,over:[...document.querySelectorAll('body *')].filter(e=>e.getBoundingClientRect().right>innerWidth+1).slice(0,8).map(e=>e.tagName+'.'+String(e.className||''))})`});
 const metrics=JSON.parse(measure.result.result.value);
 const shot=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:true});
 const file=`${outDir}\\labscope_${name}_20261218.png`;
 if(!shot.result?.data) throw new Error('captureScreenshot failed: '+JSON.stringify(shot));
 fs.writeFileSync(file,Buffer.from(shot.result.data,'base64'));
 results.push({name,...metrics,file});
}
fs.writeFileSync(outDir+'\\labscope_visual_smoke.json',JSON.stringify(results,null,2));
console.log(JSON.stringify(results,null,2));
ws.close();proc.kill();
