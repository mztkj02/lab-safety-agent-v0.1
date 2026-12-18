import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

// Real-browser video/drop/reset smoke for LabScope; no model or API calls.
const root = 'D:\\XHHinfo\\projects\\lab-safety-agent-v0.1';
const edge = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const userDir = fs.mkdtempSync(path.join(os.tmpdir(), 'labscope-video-smoke-'));
const port = 9447;
const proc = spawn(edge, ['--headless', '--disable-gpu', '--no-sandbox', `--remote-debugging-port=${port}`, `--user-data-dir=${userDir}`, 'about:blank'], { stdio: 'ignore' });
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
let ws;

try {
  await sleep(2000);
  const pageUrl = 'file:///' + root.replace(/\\/g, '/') + '/ui/index.html';
  const tab = await (await fetch(`http://127.0.0.1:${port}/json/new?${encodeURIComponent(pageUrl)}`, { method: 'PUT' })).json();
  ws = new WebSocket(tab.webSocketDebuggerUrl);
  const pending = new Map();
  let id = 0;
  ws.onmessage = event => {
    const message = JSON.parse(event.data);
    if (message.id && pending.has(message.id)) {
      pending.get(message.id)(message);
      pending.delete(message.id);
    }
  };
  await new Promise(resolve => { ws.onopen = resolve; });
  const send = (method, params = {}) => new Promise(resolve => {
    const callId = ++id;
    pending.set(callId, resolve);
    ws.send(JSON.stringify({ id: callId, method, params }));
  });
  await send('Page.reload', { ignoreCache: true });
  await sleep(2000);

  const expression = `(()=>{
    const out={
      meta:{page:location.href,userAgent:navigator.userAgent,branch:'1218noon',head:'e423f21a1e207ebcfabb9e8ea2e28d44265d95bb'},
      calls:[]
    };
    const originalSetFile=setFile;
    setFile=file=>{out.calls.push({name:file.name,type:file.type});originalSetFile(file)};
    const snapshot=file=>({
      stateFileName:state.file?.name,
      stateFileType:state.file?.type,
      stateFileMatches:state.file===file,
      previewTag:$('preview').firstElementChild?.tagName.toLowerCase(),
      fileBarHidden:$('fileBar').hidden,
      dropzoneTabIndex:$('dropzone').tabIndex
    });

    const directVideo=new File([new Uint8Array([0,0,0,24,102,116,121,112])],'direct-video.mp4',{type:'video/mp4'});
    const directCallsBefore=out.calls.length;
    setFile(directVideo);
    out.directSetFile={...snapshot(directVideo),callCount:out.calls.length-directCallsBefore};
    out.directSetFile.passed=out.directSetFile.callCount===1 && out.directSetFile.stateFileMatches && out.directSetFile.stateFileName==='direct-video.mp4' && out.directSetFile.stateFileType==='video/mp4' && out.directSetFile.previewTag==='video' && !out.directSetFile.fileBarHidden;

    const droppedVideo=new File([new Uint8Array([0,0,0,24,102,116,121,112])],'dropped-video.mp4',{type:'video/mp4'});
    const data=new DataTransfer();
    data.items.add(droppedVideo);
    const dropCallsBefore=out.calls.length;
    const dropEvent=new DragEvent('drop',{bubbles:true,cancelable:true,dataTransfer:data});
    $('preview').firstElementChild.dispatchEvent(dropEvent);
    out.videoDrop={...snapshot(droppedVideo),callCount:out.calls.length-dropCallsBefore,defaultPrevented:dropEvent.defaultPrevented};
    out.videoDrop.passed=out.videoDrop.callCount===1 && out.videoDrop.defaultPrevented && out.videoDrop.stateFileMatches && out.videoDrop.stateFileName==='dropped-video.mp4' && out.videoDrop.stateFileType==='video/mp4' && out.videoDrop.previewTag==='video' && !out.videoDrop.fileBarHidden;

    resetFileSelection();
    $('dropzone').focus();
    out.reset={
      fileCleared:state.file===null,
      previewUrlCleared:state.previewUrl===null,
      fileInputCleared:$('fileInput').value==='',
      previewCleared:$('preview').children.length===0 && $('preview').style.display==='none',
      dropzoneTabIndex:$('dropzone').tabIndex,
      dropzoneAriaHidden:$('dropzone').getAttribute('aria-hidden'),
      dropzoneFocused:document.activeElement===$('dropzone'),
      fileBarHidden:$('fileBar').hidden,
      fileNameCleared:$('fileName').textContent===''
    };
    out.reset.passed=out.reset.fileCleared && out.reset.previewUrlCleared && out.reset.fileInputCleared && out.reset.previewCleared && out.reset.dropzoneTabIndex===0 && out.reset.dropzoneAriaHidden===null && out.reset.dropzoneFocused && out.reset.fileBarHidden && out.reset.fileNameCleared;

    const png=new File([new Uint8Array([137,80,78,71])],'replacement.png',{type:'image/png'});
    const pngCallsBefore=out.calls.length;
    setFile(png);
    out.pngAfterReset={...snapshot(png),callCount:out.calls.length-pngCallsBefore};
    out.pngAfterReset.passed=out.pngAfterReset.callCount===1 && out.pngAfterReset.stateFileMatches && out.pngAfterReset.stateFileName==='replacement.png' && out.pngAfterReset.stateFileType==='image/png' && out.pngAfterReset.previewTag==='img' && !out.pngAfterReset.fileBarHidden;

    out.passed=out.directSetFile.passed && out.videoDrop.passed && out.reset.passed && out.pngAfterReset.passed && out.calls.length===3;
    return out;
  })()`;
  const response = await send('Runtime.evaluate', { expression, returnByValue: true });
  if (response.result?.exceptionDetails) throw new Error(JSON.stringify(response.result.exceptionDetails));
  const value = response.result?.result?.value;
  if (!value) throw new Error(`No browser result: ${JSON.stringify(response)}`);
  value.meta.executedAt = new Date().toISOString();
  value.crossConfirmation = { agent: 'server-api-negative', status: 'pending' };
  fs.writeFileSync(root + '/reports/fusion/labscope_video_smoke.json', JSON.stringify(value, null, 2) + '\n');
  const markdown = `# LabScope 视频拖放与移除/替换行为验证\n\n- 结果：**${value.passed ? 'PASS' : 'FAIL'}**\n- 分支 / HEAD：\`${value.meta.branch}\` / \`${value.meta.head}\`\n- 浏览器：${value.meta.userAgent}\n- 页面：\`${value.meta.page}\`\n- 方法：真实 Edge headless，通过 CDP 在页面上下文构造 \`video/mp4\` File、调用 \`setFile\` 并 dispatch 可冒泡的 \`DragEvent('drop')\`；未修改 UI、tests 或 app/src，未调用模型/API。\n\n| 检查 | 结果 | 证据 |\n| --- | --- | --- |\n| 直接 setFile 视频 | ${value.directSetFile.passed ? 'PASS' : 'FAIL'} | 调用 ${value.directSetFile.callCount} 次；state=${value.directSetFile.stateFileName} (${value.directSetFile.stateFileType})；预览 <${value.directSetFile.previewTag}> |\n| 视频 drop | ${value.videoDrop.passed ? 'PASS' : 'FAIL'} | 调用 ${value.videoDrop.callCount} 次；defaultPrevented=${value.videoDrop.defaultPrevented}；state=${value.videoDrop.stateFileName} (${value.videoDrop.stateFileType})；预览 <${value.videoDrop.previewTag}> |\n| resetFileSelection | ${value.reset.passed ? 'PASS' : 'FAIL'} | file=${value.reset.fileCleared ? 'null' : 'not null'}；previewUrl=${value.reset.previewUrlCleared ? 'null' : 'not null'}；dropzone tabIndex=${value.reset.dropzoneTabIndex}、focused=${value.reset.dropzoneFocused}；fileBar hidden=${value.reset.fileBarHidden} |\n| 重置后 setFile PNG | ${value.pngAfterReset.passed ? 'PASS' : 'FAIL'} | 调用 ${value.pngAfterReset.callCount} 次；state=${value.pngAfterReset.stateFileName} (${value.pngAfterReset.stateFileType})；预览 <${value.pngAfterReset.previewTag}> |\n\n## 双方确认\n\n- ui-video-drop：视频直接选择、拖放、移除后重置及 PNG 再选择均按上述浏览器证据判定。\n- server-api-negative：等待回执“上传路径兼容仍成立”。\n`;
  fs.writeFileSync(root + '/reports/fusion/labscope_video_smoke.md', markdown);
  console.log(JSON.stringify(value, null, 2));
  if (!value.passed) process.exitCode = 1;
} finally {
  ws?.close();
  proc.kill();
}
