// r860 全按钮点击审计（真实浏览器，Edge headless + CDP）
// 用法（在项目根目录）：
//   node reports/fusion/qa/ui_click_audit_r860.mjs --mode all
//   node reports/fusion/qa/ui_click_audit_r860.mjs --mode live --only home,tabs
// 说明：
//  - live  （http://127.0.0.1:8000）：只做非破坏性点击，写数据按钮一律 SKIPPED；
//  - temp  （http://127.0.0.1:8123）：隔离副本，写数据按钮在这里真点；
//  - 本脚本只写 reports/fusion/qa/ 与系统临时目录，不改源码/配置/活数据。
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import crypto from 'node:crypto';

const ROOT = 'D:\\XHHinfo\\projects\\lab-safety-agent-v0.1';
const QA_DIR = path.join(ROOT, 'reports', 'fusion', 'qa');
const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const LIVE = 'http://127.0.0.1:8000';
const TEMP = 'http://127.0.0.1:8123';
const VIEWPORT = { width: 1440, height: 900 };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const argv = process.argv.slice(2);
function arg(name, def = '') {
  const i = argv.indexOf('--' + name);
  return i >= 0 && argv[i + 1] ? argv[i + 1] : def;
}
const MODE = arg('mode', 'all'); // all | live | temp
const ONLY = arg('only', '').split(',').map((s) => s.trim()).filter(Boolean);
const OUT_JSON = arg('out', path.join(QA_DIR, 'UI_CLICK_AUDIT_r860.json'));
const SHOT_DIR = path.join(QA_DIR, 'ui_click_audit_r860_shots');
const TMP_BASE = path.join('D:\\XHHinfo\\tmp', 'r860_ui_click_audit');
const RUN_SCENARIOS = [
  'home', 'tabs', 'dialogs', 'report', 'fusion', 'inventory', 'events',
  'versions', 'bbox', 'feedback', 'analysis', 'settings',
];
const want = (name) => ONLY.length === 0 || ONLY.includes(name);

// 审计结论（机器可读；与 UI_CLICK_AUDIT_r860.md §2 对应）。步骤 seq 为本次实测序号。
const AUDIT_FINDINGS = [
  {
    id: 'R860-P1', severity: 'P1', kind: 'functional',
    title: '纠错反馈生成草案后的「确认并晋升为 vX」按钮必失败（POST /api/promote 400）',
    evidenceSteps: [{ mode: 'temp', seq: 138 }],
    observed: ['POST /api/promote -> HTTP 400', 'alert: v0.18 未通过开发集统计闸门（accepted≠true），不能晋升。请先在同一开发集跑闸门；只是回到历史版本请用回滚。', 'state.currentVersion before=after=v0.9-rules-fast', 'temp versions: v0.18 status=pending_human_confirmation, can_promote=false, gate_accepted=null, can_withdraw=true'],
    rootCause: 'manual feedback draft change_log[-1] has no dev_metrics -> gate_accepted=null -> can_promote=false; #promoteInline/promote() ignore can_promote and always POST /api/promote.',
    files: ['ui/index.html:3532-3536', 'ui/index.html:3599-3614', 'app/server.py:3318-3328', 'app/server.py:3470', 'src/self_evolution.py:769'],
    impact: 'GUI 上「纠错→晋升」唯一入口 100% 失败；无数据丢失；可重复点击反复 400。',
  },
  {
    id: 'R860-P2', severity: 'P2', kind: 'ux-gap',
    title: 'can_withdraw=true 的草案（v0.14-v0.18）在「策略版本」页没有撤回/回滚按钮',
    evidenceSteps: [],
    observed: ['GET /api/versions: v0.14-v0.17 origin=review_auto_feedback_r841, v0.18 origin=manual_feedback_r841; all status=pending_human_confirmation, can_promote=false, can_rollback=false, can_withdraw=true', 'versions-after-feedback state only has data-promote/data-rollback buttons for v0.5/v0.7/v0.8; no action for v0.14-v0.18'],
    rootCause: 'renderVersions() only checks d.can_promote / d.can_rollback, never d.can_withdraw, although server exposes can_withdraw and /api/rollback supports withdrawing these drafts.',
    files: ['ui/index.html:3567-3571', 'app/server.py:3500-3504', 'app/server.py:3363-3372'],
    impact: '复核自动草稿与手动草稿无法在 GUI 清理，版本列表持续堆积（本次 4 次复核 + 1 次反馈 = 5 条）。',
  },
  {
    id: 'R860-P3', severity: 'P3', kind: 'cosmetic',
    title: '报告下载文件名重复拼接 sample_id',
    evidenceSteps: [{ mode: 'live', seq: 80 }, { mode: 'live', seq: 81 }, { mode: 'temp', seq: 81 }, { mode: 'temp', seq: 82 }],
    observed: ['live: 20261211_110058_348889_synth_ppe_missing_02_synth_ppe_missing_02_report.md (3399B) / .json (5344B)', 'temp: 20261211_103051_synth_ppe_missing_01_synth_ppe_missing_01_report.md (3181B) / .json (5063B)'],
    rootCause: 'report_id already contains sample_id; download() prepends reportId then appends `${sampleId}_report`.',
    files: ['ui/index.html:3640-3670'],
    impact: '仅文件名可读性；内容/下载正常。',
  },
];
const ERROR_INVENTORY = {
  unexpectedHttpErrors: [{ mode: 'temp', seq: 138, status: 400, method: 'POST', url: '/api/promote' }],
  expectedValidationErrors: [{ mode: 'temp', seq: 151, status: 400, method: 'POST', url: '/api/settings/test', message: '连接失败：请先填写 API Key' }],
  jsExceptions: 0, consoleErrors: 2, consoleWarnings: 0, netFailed: 0, server5xx: 0,
  note: '两条 console.error 均为上述 400 的浏览器资源日志（Failed to load resource）。',
};

/* ============================================================
 * 页面内注入脚本：枚举 / 定位 / 快照
 * ============================================================ */
function pageHelpers() {
  const BTN_SEL = 'button, a[href], input[type="button" i], input[type="submit" i], input[type="reset" i], [role="button"], [role="tab"], summary';
  const CTRL_SEL = 'select, input:not([type="hidden"]):not([type="file"]), textarea';
  const norm = (s) => String(s == null ? '' : s).replace(/\s+/g, ' ').trim();
  const isVis = (el) => {
    if (!el || !el.isConnected) return false;
    const dlg = el.closest('dialog');
    if (dlg && !dlg.open) return false;
    if (el.closest('[inert]')) return false;
    if (el.hidden) return false;
    let cs;
    try { cs = getComputedStyle(el); } catch (e) { return false; }
    if (cs.display === 'none' || cs.visibility === 'hidden' || cs.visibility === 'collapse' || Number(cs.opacity) === 0) return false;
    if (el.checkVisibility && !el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true })) return false;
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) return false;
    return true;
  };
  const strip = (o) => { const c = { ...o }; delete c.el; return c; };
  const collectButtons = () => {
    const seen = new Map();
    const items = [];
    for (const el of document.querySelectorAll(BTN_SEL)) {
      if (!isVis(el)) continue;
      const text = norm(el.innerText || el.textContent || '');
      const aria = norm(el.getAttribute('aria-label') || '');
      const title = norm(el.getAttribute('title') || '');
      const label = text || aria || title;
      const id = el.id || '';
      const dlg = el.closest('dialog');
      const data = {};
      for (const a of el.attributes) if (a.name.startsWith('data-')) data[a.name] = a.value;
      const typeKey = id ? 'id:' + id : 'text:' + label;
      const dataSig = Object.keys(data).sort().map((k) => k + '=' + data[k]).join('&');
      const scope = dlg ? 'dialog=' + dlg.id : '';
      let occKey = typeKey + (dataSig ? '|' + dataSig : '') + (scope ? '|' + scope : '');
      const n = (seen.get(occKey) || 0) + 1;
      seen.set(occKey, n);
      if (n > 1) occKey += '#' + n;
      const r = el.getBoundingClientRect();
      const disabled = !!el.disabled || el.getAttribute('aria-disabled') === 'true';
      items.push({
        occKey, typeKey, id, tag: el.tagName.toLowerCase(), text, label, aria, title, data,
        role: el.getAttribute('role') || '', disabled, panel: document.body.dataset.page || '',
        dialog: dlg ? dlg.id : '', inViewport: r.top >= 0 && r.left >= 0 && r.bottom <= innerHeight && r.right <= innerWidth,
        x: Math.round(r.left + r.width / 2), y: Math.round(r.top + r.height / 2),
        w: Math.round(r.width), h: Math.round(r.height), el,
      });
    }
    return items;
  };
  const collectControls = () => {
    const seen = new Map();
    const out = [];
    for (const el of document.querySelectorAll(CTRL_SEL)) {
      if (!isVis(el)) continue;
      const id = el.id || '';
      const lbl = (() => {
        if (el.getAttribute('aria-label')) return norm(el.getAttribute('aria-label'));
        if (id) { const l = document.querySelector('label[for="' + id + '"]'); if (l) return norm(l.innerText); }
        const p = el.closest('label'); if (p) return norm(p.innerText).slice(0, 60);
        return norm(el.getAttribute('placeholder') || el.getAttribute('name') || '');
      })();
      const typeKey = 'control:' + (id || lbl || el.tagName.toLowerCase());
      let occKey = typeKey;
      const n = (seen.get(occKey) || 0) + 1; seen.set(occKey, n);
      if (n > 1) occKey += '#' + n;
      const dlg = el.closest('dialog');
      let value = el.value;
      if (el.type === 'checkbox' || el.type === 'radio') value = String(el.checked);
      out.push({
        occKey, typeKey, id, tag: el.tagName.toLowerCase(), type: el.getAttribute('type') || '',
        label: lbl, value: String(value ?? '').slice(0, 80), disabled: !!el.disabled,
        dialog: dlg ? dlg.id : '', options: el.tagName === 'SELECT' ? [...el.options].map((o) => o.value) : undefined,
      });
    }
    return out;
  };
  const hashes = () => {
    const bodyText = document.body.innerText || '';
    let h = 5381;
    for (let i = 0; i < bodyText.length; i++) h = ((h * 33) ^ bodyText.charCodeAt(i)) >>> 0;
    const inputs = [...document.querySelectorAll('input,select,textarea')].filter(isVis).map((e) => {
      let v = e.value;
      if (e.type === 'checkbox' || e.type === 'radio') v = String(e.checked);
      return (e.id || e.name || e.tagName) + '=' + String(v == null ? '' : v);
    });
    let ih = 5381;
    const is = inputs.join('\u0001');
    for (let i = 0; i < is.length; i++) ih = ((ih * 33) ^ is.charCodeAt(i)) >>> 0;
    return { bodyText, textHash: 'h' + h.toString(16), textLen: bodyText.length, inputHash: 'i' + ih.toString(16) };
  };
  const noticeText = (id) => {
    const el = document.getElementById(id);
    if (!el || !isVis(el)) return '';
    return norm(el.innerText || '').slice(0, 260);
  };
  const NOTICE_IDS = ['progress', 'resultBanner', 'settingsMsg', 'invMsg', 'eventSummary', 'eventQuickMsg', 'eventReviewMsg', 'bboxResult', 'bboxHint', 'bboxReportInfo', 'fbResult', 'twinBox', 'eventQuickReviewer', 'bboxResult'];
  function snapshot() {
    const { bodyText, textHash, textLen, inputHash } = hashes();
    const dialogs = [...document.querySelectorAll('dialog[open]')].map((d) => d.id);
    const st = (typeof state !== 'undefined' && state) || {};
    const stateView = {
      live: !!st.live, hasReport: !!st.report, reportId: (st.report && st.report.report_id) || '',
      sampleId: (st.report && st.report.sample_id) || '', file: (st.file && st.file.name) || '',
      currentVersion: st.currentVersion || '', eventsLen: st.events ? st.events.length : null,
      queueCount: st.queueCount == null ? null : st.queueCount, selectedEvent: (st.selectedEvent && st.selectedEvent.event_id) || '',
      fusionMsg: st.fusionMsg ? st.fusionMsg.text : '', fusionBusy: st.fusionBusy || '',
      gatewayLoading: !!st.gatewayLoading, modelRefError: st.modelRefError || '',
      bboxCorrection: (st.bboxCorrection && st.bboxCorrection.correction_id) || '',
      bboxCorrStatus: (st.bboxCorrection && st.bboxCorrection.status) || '',
      versionsLen: st.versions ? st.versions.length : null, bbox: st.bbox || null,
      pendingAiPreset: st.pendingAiPreset ? st.pendingAiPreset.provider : '',
      fusionDraftKeys: Object.keys(st.fusionDraft || {}).sort().join(','),
      fusionWeight: (() => { try { return st.fusionSources.sources.map((x) => x.name + ':' + x.enabled + ':' + x.weight).join(','); } catch (e) { return ''; } })(),
    };
    const el = (id) => document.getElementById(id);
    const flags = {
      bodyClass: document.body.className, page: document.body.dataset.page || '',
      activeTab: (document.querySelector('.tab.active') || {}).id || '',
      detailsOpen: [...document.querySelectorAll('details[open]')].map((d) => norm((d.querySelector('summary') || {}).innerText || '')).join('|'),
      selDisplay: el('bboxSelection') ? getComputedStyle(el('bboxSelection')).display : '',
      previewDisplay: el('preview') ? getComputedStyle(el('preview')).display : '',
      fileBarHidden: el('fileBar') ? el('fileBar').hidden : null,
      bboxEditorDisplay: el('bboxEditor') ? getComputedStyle(el('bboxEditor')).display : '',
      eventDetailDisplay: el('eventDetail') ? getComputedStyle(el('eventDetail')).display : '',
      eventResolutionDisplay: el('eventResolutionField') ? getComputedStyle(el('eventResolutionField')).display : '',
      bboxImgSrc: el('bboxImage') ? (el('bboxImage').getAttribute('src') || '').slice(-90) : '',
      frameOptions: el('bboxFrame') ? el('bboxFrame').options.length : null,
      sampleCount: document.querySelectorAll('#sampleGrid button').length,
      navExpanded: el('navToggle') ? el('navToggle').getAttribute('aria-expanded') : '',
      advancedMark: el('optionsMark') ? el('optionsMark').hidden : null,
    };
    const notices = {};
    for (const id of NOTICE_IDS) { const t = noticeText(id); if (t) notices[id] = t; }
    const q = (sel) => [...document.querySelectorAll(sel)].filter(isVis).map((e) => norm(e.innerText || '')).filter(Boolean);
    return {
      textHash, textLen, inputHash, dialogs, state: stateView, flags, notices,
      errors: q('.banner.err, [role="alert"]'), warnings: q('.banner.warn'),
      fusionMsgText: st.fusionMsg ? st.fusionMsg.text : '',
      hash: textHash + '|' + inputHash + '|' + dialogs.join(',') + '|' + JSON.stringify(flags),
    };
  }
  function enumerate() {
    const bs = collectButtons();
    return {
      page: document.body.dataset.page || '', title: document.title,
      dialogs: [...document.querySelectorAll('dialog[open]')].map((d) => d.id),
      buttons: bs.map(strip), controls: collectControls(),
    };
  }
  function findOcc(loc) {
    const items = collectButtons();
    let hit;
    if (loc.id) hit = items.find((i) => i.typeKey === 'id:' + loc.id);
    else if (loc.sel) hit = items.find((i) => i.el.matches(loc.sel));
    else if (loc.occ) hit = items.find((i) => i.occKey === loc.occ);
    else {
      hit = items.find((i) => i.typeKey === loc.type
        && (loc.dialog === undefined || i.dialog === loc.dialog)
        && (!loc.data || Object.entries(loc.data).every(([k, v]) => i.data[k] === v))
        && (!loc.textContains || i.text.includes(loc.textContains)));
    }
    return hit ? hit.occKey : null;
  }
  function center(occ) {
    const hit = collectButtons().find((i) => i.occKey === occ);
    if (!hit) return { ok: false, reason: 'not-found' };
    const el = hit.el;
    try { el.scrollIntoView({ block: 'center', inline: 'center', behavior: 'instant' }); } catch (e) { el.scrollIntoView(); }
    const r = el.getBoundingClientRect();
    const x = Math.round(r.left + r.width / 2), y = Math.round(r.top + r.height / 2);
    let top = null, covered = false;
    try {
      const t = document.elementFromPoint(x, y);
      if (t) {
        top = t.tagName.toLowerCase() + (t.id ? '#' + t.id : '') + (t.className && typeof t.className === 'string' ? '.' + t.className.split(/\s+/)[0] : '');
        if (!(t === el || el.contains(t) || t.contains(el))) covered = true;
      }
    } catch (e) { /* ignore */ }
    const item = strip(hit);
    return { ok: true, x, y, covered, top, rect: { left: Math.round(r.left), top: Math.round(r.top), width: Math.round(r.width), height: Math.round(r.height) }, item };
  }
  window.__uiAudit = { enumerate, snapshot, findOcc, center, isVis };
}

const INJECT = '(' + pageHelpers.toString() + ')();';

/* ============================================================
 * 极简 CDP 客户端
 * ============================================================ */
class BrowserSession {
  constructor({ mode, base, port, downloadDir }) {
    this.mode = mode; this.base = base; this.port = port; this.downloadDir = downloadDir;
    this.pending = new Map(); this.nextId = 0;
    this.currentStep = null; this.inflight = new Set(); this.reqMeta = new Map();
    this.knownTargets = new Set(); this.inflightDownloads = new Map();
    this.bootErrors = [];
    this.ws = null; this.proc = null;
  }
  async start() {
    fs.rmSync(this.downloadDir, { recursive: true, force: true });
    fs.mkdirSync(this.downloadDir, { recursive: true });
    const userDir = fs.mkdtempSync(path.join(os.tmpdir(), 'r860-edge-' + this.mode + '-'));
    this.proc = spawn(EDGE, [
      '--headless=new', '--disable-gpu', '--no-sandbox', '--disable-extensions',
      '--no-first-run', '--no-default-browser-check', '--disable-background-networking',
      '--disable-component-update', '--disable-sync', '--mute-audio',
      '--window-size=' + VIEWPORT.width + ',' + VIEWPORT.height,
      '--remote-debugging-port=' + this.port, '--user-data-dir=' + userDir, 'about:blank',
    ], { stdio: 'ignore' });
    let version = null;
    for (let i = 0; i < 80; i++) {
      try { const r = await fetch('http://127.0.0.1:' + this.port + '/json/version'); if (r.ok) { version = await r.json(); break; } } catch (e) { /* retry */ }
      await sleep(200);
    }
    if (!version) throw new Error('CDP endpoint not ready');
    this.engine = { browser: version.Browser, userAgent: version['User-Agent'] };
    const tab = await (await fetch('http://127.0.0.1:' + this.port + '/json/new?about:blank', { method: 'PUT' })).json();
    this.pageTargetId = tab.id;
    this.ws = new WebSocket(tab.webSocketDebuggerUrl);
    await new Promise((res, rej) => { this.ws.onopen = res; this.ws.onerror = rej; });
    this.ws.onmessage = (ev) => this.onMessage(JSON.parse(ev.data));
    await this.send('Page.enable');
    await this.send('Runtime.enable');
    await this.send('Log.enable');
    await this.send('Network.enable');
    try { await this.send('Page.setInterceptFileChooserDialog', { enabled: true }); } catch (e) { this.fileChooserSupported = false; }
    try { await this.send('Browser.setDownloadBehavior', { behavior: 'allow', downloadPath: this.downloadDir, eventsEnabled: true }); } catch (e) {
      try { await this.send('Page.setDownloadBehavior', { behavior: 'allow', downloadPath: this.downloadDir }); } catch (e2) { /* ignore */ }
    }
    try { await this.send('Target.setDiscoverTargets', { discover: true }); } catch (e) { /* ignore */ }
    await this.send('Page.addScriptToEvaluateOnNewDocument', { source: INJECT });
    await this.send('Emulation.setDeviceMetricsOverride', { width: VIEWPORT.width, height: VIEWPORT.height, deviceScaleFactor: 1, mobile: false });
  }
  onMessage(m) {
    if (m.id && this.pending.has(m.id)) { const { resolve } = this.pending.get(m.id); this.pending.delete(m.id); resolve(m); return; }
    const step = this.currentStep;
    const p = m.params || {};
    if (m.method === 'Runtime.exceptionThrown') {
      const d = p.exceptionDetails || {};
      const text = String((d.exception && (d.exception.description || d.exception.value)) || d.text || '').slice(0, 800);
      const rec = { type: 'exception', text };
      if (step) step.exceptions.push(rec); else this.bootErrors.push(rec);
    } else if (m.method === 'Runtime.consoleAPICalled') {
      if (['error', 'warning', 'assert'].includes(p.type)) {
        const text = (p.args || []).map((a) => (a.value !== undefined ? String(a.value) : (a.description || a.type || ''))).join(' ').slice(0, 800);
        const rec = { type: 'console.' + p.type, text };
        if (step) { if (p.type === 'error' || p.type === 'assert') step.consoleErrors.push(rec); else step.consoleWarnings.push(rec); } else if (p.type !== 'warning') this.bootErrors.push(rec);
      }
    } else if (m.method === 'Log.entryAdded') {
      const e = p.entry || {};
      if (e.level === 'error') {
        const rec = { type: 'log.error', text: String(e.text || '').slice(0, 500), url: e.url || '' };
        if (step) step.consoleErrors.push(rec); else this.bootErrors.push(rec);
      }
    } else if (m.method === 'Network.requestWillBeSent') {
      this.inflight.add(p.requestId);
      const r = p.request || {};
      this.reqMeta.set(p.requestId, { url: String(r.url || ''), method: r.method || 'GET', type: p.type || '' });
      if (step && !/^(data|blob|about):/.test(r.url || '')) step.network.push({ method: r.method || 'GET', url: String(r.url || '').replace(this.base, ''), type: p.type || '' });
    } else if (m.method === 'Network.responseReceived') {
      const r = p.response || {};
      if (r.status >= 400) {
        const meta = this.reqMeta.get(p.requestId) || {};
        const rec = { status: r.status, url: String(r.url || '').replace(this.base, ''), method: meta.method || '', type: p.type || '' };
        if (step) step.httpErrors.push(rec); else this.bootErrors.push({ type: 'http', ...rec });
      }
      if (step) { const hit = step.network.find((n) => n.url === String(r.url || '').replace(this.base, '') && n.status === undefined); if (hit) hit.status = r.status; }
    } else if (m.method === 'Network.loadingFinished') {
      this.inflight.delete(p.requestId); this.reqMeta.delete(p.requestId);
    } else if (m.method === 'Network.loadingFailed') {
      this.inflight.delete(p.requestId);
      const meta = this.reqMeta.get(p.requestId) || {};
      this.reqMeta.delete(p.requestId);
      if (step && p.errorText !== 'net::ERR_ABORTED') step.netFailed.push({ errorText: p.errorText || '', url: String(meta.url || '').replace(this.base, ''), type: p.type || '' });
    } else if (m.method === 'Page.javascriptDialogOpening') {
      const d = { type: p.type, message: String(p.message || '').slice(0, 600), defaultPrompt: p.defaultPrompt || '' };
      if (step) step.dialogs.push(d);
      const promptText = (step && step.promptText) || 'r860-audit';
      this.send('Page.handleJavaScriptDialog', { accept: true, promptText }).catch(() => {});
    } else if (m.method === 'Page.fileChooserOpened') {
      if (step) step.fileChoosers.push({ mode: p.mode || '', backendNodeId: p.backendNodeId || 0 });
    } else if (m.method === 'Browser.downloadWillBegin') {
      if (step) step.downloads.push({ guid: p.guid, suggestedFilename: p.suggestedFilename || '', state: 'started' });
      this.inflightDownloads.set(p.guid, { state: 'started', suggestedFilename: p.suggestedFilename || '' });
    } else if (m.method === 'Browser.downloadProgress') {
      const d = step && step.downloads.find((x) => x.guid === p.guid);
      if (d) d.state = p.state || d.state;
      this.inflightDownloads.set(p.guid, { state: p.state || '', suggestedFilename: (this.inflightDownloads.get(p.guid) || {}).suggestedFilename || '' });
    } else if (m.method === 'Target.targetCreated') {
      const ti = p.targetInfo || {};
      if (ti.type === 'page' && ti.targetId !== this.pageTargetId && !this.knownTargets.has(ti.targetId)) {
        this.knownTargets.add(ti.targetId);
        if (step) step.newTargets.push({ targetId: ti.targetId, url: ti.url || '', title: ti.title || '' });
      }
    }
  }
  send(method, params = {}) {
    return new Promise((resolve, reject) => {
      const id = ++this.nextId;
      const timer = setTimeout(() => { if (this.pending.has(id)) { this.pending.delete(id); reject(new Error('CDP timeout: ' + method)); } }, 30000);
      this.pending.set(id, { resolve: (m) => { clearTimeout(timer); if (m.error) reject(new Error(method + ': ' + JSON.stringify(m.error))); else resolve(m.result || {}); } });
      try { this.ws.send(JSON.stringify({ id, method, params })); } catch (e) { clearTimeout(timer); this.pending.delete(id); reject(e); }
    });
  }
  async ev(expression) {
    const r = await this.send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
    if (r.exceptionDetails) throw new Error('page JS: ' + JSON.stringify(r.exceptionDetails).slice(0, 900));
    return r.result ? r.result.value : undefined;
  }
  async evJSON(expression) {
    const v = await this.ev(expression);
    return v === undefined || v === null ? v : JSON.parse(v);
  }
  async navigate(url) {
    this.currentStep = null;
    this.inflight.clear();
    await this.send('Page.navigate', { url });
    await sleep(250);
    for (let i = 0; i < 120; i++) {
      try {
        const ok = await this.ev("document.readyState==='complete' && typeof state!=='undefined' && state.live===true && !!window.__uiAudit");
        if (ok) return true;
      } catch (e) { /* navigating */ }
      await sleep(150);
    }
    throw new Error('page did not become live: ' + url);
  }
  async waitQuiet(maxMs = 6000) {
    const t0 = Date.now();
    while (Date.now() - t0 < maxMs && this.inflight.size > 0) await sleep(80);
    await sleep(120);
    while (Date.now() - t0 < maxMs && this.inflight.size > 0) await sleep(80);
  }
  async screenshot(file) {
    try {
      const r = await this.send('Page.captureScreenshot', { format: 'png' });
      fs.writeFileSync(file, Buffer.from(r.data, 'base64'));
      return fs.statSync(file).size;
    } catch (e) { return 0; }
  }
  async close() {
    try { this.ws && this.ws.close(); } catch (e) { /* ignore */ }
    try { this.proc && this.proc.kill(); } catch (e) { /* ignore */ }
  }
  async closeExtraTargets() {
    for (const tid of [...this.knownTargets]) {
      if (tid === this.pageTargetId) continue;
      try { await this.send('Target.closeTarget', { targetId: tid }); } catch (e) { /* ignore */ }
      this.knownTargets.delete(tid);
    }
  }
}

/* ============================================================
 * 审计器：步骤执行、覆盖登记、分类
 * ============================================================ */
class Audit {
  constructor(session, { mode }) {
    this.s = session; this.mode = mode; this.base = session.base;
    this.types = new Map(); this.occurrences = new Map(); this.controls = new Map();
    this.states = []; this.steps = []; this.shots = [];
    this.controlChecks = [];
    this.activeScenario = 'init'; this.seq = 0;
  }
  async checkControl(name, fn, verify) {
    try {
      const r = await fn(this);
      await sleep(280);
      const ok = verify ? await this.s.ev(verify) : true;
      this.controlChecks.push({ name, ok: !!ok, detail: r == null ? '' : String(r).slice(0, 120), at: new Date().toISOString() });
      console.log('  [CTRL ' + (ok ? 'OK' : 'FAIL') + '] ' + name + ' ' + (r == null ? '' : String(r).slice(0, 80)));
      return !!ok;
    } catch (e) {
      this.controlChecks.push({ name, ok: false, detail: String(e && e.message || e).slice(0, 200), at: new Date().toISOString() });
      console.log('  [CTRL FAIL] ' + name + ' ' + e.message);
      return false;
    }
  }
  async loadHome(urlSuffix = '?audit=r860') {
    await this.s.navigate(this.base + '/' + urlSuffix);
    await this.s.waitQuiet(10000);
    await sleep(450);
    await this.s.waitQuiet(5000);
  }
  async loadLatest() {
    await this.loadHome();
    await this.act({ name: '最近分析', loc: { id: 'latestBtn' }, until: '!!(state.report && state.report.report_id)', maxWait: 12000, minWait: 350 });
    await this.remember('report-loaded');
  }
  async shot(name) {
    const file = path.join(SHOT_DIR, this.mode + '_' + (name.endsWith('.png') ? name : name + '.png'));
    const bytes = await this.s.screenshot(file);
    this.shots.push({ name: path.basename(file), bytes, at: new Date().toISOString() });
    return file;
  }
  registerEnumerated(label, en) {
    for (const b of en.buttons) {
      if (!this.types.has(b.typeKey)) this.types.set(b.typeKey, { typeKey: b.typeKey, id: b.id, text: b.label, tag: b.tag, occurrences: new Set(), states: new Set(), steps: [] });
      const t = this.types.get(b.typeKey);
      t.occurrences.add(b.occKey); t.states.add(label);
      if (!this.occurrences.has(b.occKey)) this.occurrences.set(b.occKey, { occKey: b.occKey, typeKey: b.typeKey, id: b.id, text: b.label, aria: b.aria, tag: b.tag, data: b.data, dialog: b.dialog, states: new Set(), disabledIn: new Set(), clicked: 0, failed: 0, dead: 0, skipped: 0, steps: [] });
      const o = this.occurrences.get(b.occKey);
      o.states.add(label);
      if (b.disabled) o.disabledIn.add(label);
    }
    for (const c of en.controls) {
      if (!this.controls.has(c.typeKey)) this.controls.set(c.typeKey, { typeKey: c.typeKey, control: c, states: new Set() });
      this.controls.get(c.typeKey).states.add(label);
    }
    const summary = {
      label, page: en.page, dialogs: en.dialogs, buttonCount: en.buttons.length,
      typeCount: new Set(en.buttons.map((b) => b.typeKey)).size,
      controlCount: en.controls.length,
      buttons: en.buttons.map((b) => ({ occKey: b.occKey, typeKey: b.typeKey, text: b.label, disabled: b.disabled, tag: b.tag, dialog: b.dialog })),
      controls: en.controls.map((c) => ({ typeKey: c.typeKey, label: c.label, value: c.value, disabled: c.disabled })),
    };
    this.states.push(summary);
    return summary;
  }
  async remember(label) {
    await sleep(120);
    const en = await this.s.evJSON('JSON.stringify(window.__uiAudit.enumerate())');
    const sum = this.registerEnumerated(label, en);
    console.log('  [enumerate] ' + label + ': ' + sum.buttonCount + ' buttons / ' + sum.typeCount + ' types / ' + sum.controlCount + ' controls; dialogs=' + (en.dialogs.join(',') || '-'));
    return sum;
  }
  async snap() { return await this.s.evJSON('JSON.stringify(window.__uiAudit.snapshot())'); }
  async fill(selector, value) {
    const expr = `(() => { const el = document.querySelector(${JSON.stringify(selector)}); if (!el) return 'missing'; const proto = el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : (el.tagName === 'SELECT' ? HTMLSelectElement.prototype : HTMLInputElement.prototype); const desc = Object.getOwnPropertyDescriptor(proto, 'value'); if (desc && desc.set) desc.set.call(el, ${JSON.stringify(value)}); else el.value = ${JSON.stringify(value)}; el.dispatchEvent(new Event('input', { bubbles: true })); el.dispatchEvent(new Event('change', { bubbles: true })); return 'ok'; })()`;
    return await this.s.ev(expr);
  }
  async setCheck(selector, checked) {
    const expr = `(() => { const el = document.querySelector(${JSON.stringify(selector)}); if (!el) return 'missing'; el.checked = ${checked ? 'true' : 'false'}; el.dispatchEvent(new Event('input', { bubbles: true })); el.dispatchEvent(new Event('change', { bubbles: true })); return 'ok'; })()`;
    return await this.s.ev(expr);
  }
  async select(selector, value) {
    const expr = `(() => { const el = document.querySelector(${JSON.stringify(selector)}); if (!el) return 'missing'; el.value = ${JSON.stringify(value)}; el.dispatchEvent(new Event('change', { bubbles: true })); return 'ok'; })()`;
    return await this.s.ev(expr);
  }
  classify(spec, step, before, after) {
    const allow = spec.allowError || null;
    const errTexts = [...step.exceptions.map((e) => e.text), ...step.consoleErrors.map((e) => e.text), ...step.httpErrors.map((e) => 'HTTP ' + e.status + ' ' + e.method + ' ' + e.url), ...(after.errors || []).filter((t) => !(before.errors || []).includes(t))];
    const alertErrs = step.dialogs.filter((d) => (d.type === 'alert' || d.type === 'confirm') && /失败|错误|不能|未通过|非法|缺少|请先|禁止|异常/.test(d.message || ''));
    if (allow) {
      const all = errTexts.join(' || ') + ' || ' + alertErrs.map((d) => d.message).join(' || ');
      if (!all.trim()) return { outcome: 'failed', reason: '预期出现校验错误，但没有任何错误提示' };
      const rx = allow instanceof RegExp ? allow : new RegExp(String(allow));
      if (!rx.test(all)) return { outcome: 'failed', reason: '错误提示与预期不符：' + all.slice(0, 300) };
      return { outcome: 'passed', reason: '符合预期的校验失败（已展示错误提示）' };
    }
    if (step.exceptions.length) return { outcome: 'failed', reason: 'JS 异常：' + step.exceptions[0].text.slice(0, 180) };
    if (step.consoleErrors.length) return { outcome: 'failed', reason: 'console.error：' + step.consoleErrors[0].text.slice(0, 180) };
    if (step.httpErrors.length) return { outcome: 'failed', reason: 'HTTP ' + step.httpErrors[0].status + ' ' + step.httpErrors[0].url };
    if (errTexts.length) return { outcome: 'failed', reason: '页面报错：' + errTexts[0].slice(0, 180) };
    if (alertErrs.length) return { outcome: 'failed', reason: '弹窗报错：' + alertErrs[0].message.slice(0, 180) };
    const changed = before.hash !== after.hash;
    const hasNet = step.network.length > 0;
    const hasDialogs = step.dialogs.length > 0;
    const hasFC = step.fileChoosers.length > 0;
    const hasDL = step.downloads.length > 0;
    const hasTarget = step.newTargets.length > 0;
    if (!changed && !hasNet && !hasDialogs && !hasFC && !hasDL && !hasTarget && !spec.expectNoChange) {
      return { outcome: 'dead', reason: '点击后无 DOM/state/输入变化，无网络请求、弹窗、下载或文件选择器' };
    }
    let reason = '';
    if (changed) reason = 'DOM/state 有变化';
    else if (hasNet) reason = '触发网络请求（响应后无可见变化）';
    else if (hasFC) reason = '打开文件选择器';
    else if (hasDL) reason = '触发下载';
    else if (hasDialogs) reason = '触发 ' + step.dialogs.map((d) => d.type).join('/') + ' 对话框';
    else if (hasTarget) reason = '打开新标签页';
    else if (spec.expectNoChange) reason = '预期 no-op（保持原状）';
    return { outcome: 'passed', reason };
  }
  async act(spec) {
    const step = {
      seq: ++this.seq, mode: this.mode, scenario: spec.scenario || this.activeScenario, name: spec.name || '',
      write: !!spec.write, clicked: false, outcome: 'unavailable', reason: '',
      target: null, before: null, after: null, domChanged: false,
      network: [], httpErrors: [], consoleErrors: [], consoleWarnings: [], exceptions: [], dialogs: [], fileChoosers: [], downloads: [], newTargets: [], netFailed: [],
      noticesAfter: {}, newErrors: [], newWarnings: [], notes: spec.note || '', durationMs: 0,
    };
    if (spec.scenario) this.activeScenario = spec.scenario;
    const occ = await this.s.evJSON('JSON.stringify(window.__uiAudit.findOcc(' + JSON.stringify(spec.loc || {}) + '))');
    if (!occ) {
      step.reason = '未找到可见目标' + (spec.optional ? '（可选）' : '');
      if (!spec.optional) console.log('  [MISS] ' + step.name + ' -> ' + JSON.stringify(spec.loc));
      this.steps.push(step); return step;
    }
    let center0 = await this.s.evJSON('JSON.stringify(window.__uiAudit.center(' + JSON.stringify(occ) + '))');
    if (!center0.ok) { step.reason = '目标不可定位：' + center0.reason; this.steps.push(step); return step; }
    step.target = { occKey: occ, ...center0.item, coveredBy: center0.covered ? center0.top : '' };
    if (spec.write && this.mode === 'live') {
      step.outcome = 'skipped'; step.reason = '写数据按钮：活数据保护，仅登记；在隔离副本 temp 上实测';
      this.steps.push(step); return step;
    }
    if (spec.onlyTemp && this.mode === 'live') {
      step.outcome = 'skipped'; step.reason = '仅隔离/模拟副本可达，live 上不可用'; this.steps.push(step); return step;
    }
    if (center0.item.disabled) {
      step.outcome = 'skipped'; step.reason = '按钮当前为 disabled（不可点）'; this.steps.push(step); return step;
    }
    if (spec.skip) { step.outcome = 'skipped'; step.reason = spec.skip; this.steps.push(step); return step; }
    if (spec.prep) { try { await spec.prep(this); } catch (e) { step.outcome = 'failed'; step.reason = 'prep 失败：' + e.message; this.steps.push(step); return step; } }
    // prep 可能滚动了页面（例如框选拖动图片），重新定位并滚动到目标再点
    center0 = await this.s.evJSON('JSON.stringify(window.__uiAudit.center(' + JSON.stringify(occ) + '))');
    if (!center0.ok) { step.outcome = 'unavailable'; step.reason = 'prep 后目标不可定位：' + center0.reason; this.steps.push(step); return step; }
    step.target = { occKey: occ, ...center0.item, coveredBy: center0.covered ? center0.top : '' };
    if (center0.covered && !spec.forceClick) {
      // 被遮挡：不发送不确定的输入
      step.outcome = 'blocked'; step.reason = '目标被其它元素遮挡：' + center0.top; this.steps.push(step); return step;
    }
    step.clickAt = { x: center0.x, y: center0.y, top: center0.top, covered: !!center0.covered, rect: center0.rect };
    const before = await this.snap();
    step.before = { state: before.state, flags: before.flags, dialogs: before.dialogs, errors: before.errors, textHead: before.textHead };
    this.s.currentStep = step;
    if (spec.promptText) step.promptText = spec.promptText;
    const t0 = Date.now();
    try {
      await this.s.send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: center0.x, y: center0.y, button: 'none' });
      await sleep(40);
      await this.s.send('Input.dispatchMouseEvent', { type: 'mousePressed', x: center0.x, y: center0.y, button: 'left', buttons: 1, clickCount: 1 });
      await sleep(40);
      await this.s.send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: center0.x, y: center0.y, button: 'left', buttons: 0, clickCount: 1 });
      step.clicked = true;
      // 等待条件：until 或网络静默
      const startWait = Date.now();
      await sleep(spec.minWait == null ? 320 : spec.minWait);
      const maxWait = spec.maxWait == null ? 7000 : spec.maxWait;
      if (spec.until) {
        let ok = false;
        while (Date.now() - startWait < maxWait) {
          try { ok = !!(await this.s.ev(spec.until)); } catch (e) { ok = false; }
          if (ok) break;
          await sleep(100);
        }
        step.untilMet = ok;
        if (ok) { const t2 = Date.now(); while (Date.now() - t2 < 2500 && this.s.inflight.size > 0) await sleep(80); }
      } else {
        while (Date.now() - startWait < maxWait) {
          if (this.s.inflight.size === 0) { await sleep(130); if (this.s.inflight.size === 0) break; }
          await sleep(80);
        }
        if (spec.extraWait) await sleep(spec.extraWait);
      }
      if (spec.waitDownload) {
        const t3 = Date.now();
        while (Date.now() - t3 < 5000) {
          if (step.downloads.some((d) => d.state === 'completed')) break;
          await sleep(100);
        }
        await sleep(300);
        step.downloadedFiles = fs.readdirSync(this.s.downloadDir).filter((f) => !f.endsWith('.crdownload')).map((f) => ({ name: f, bytes: fs.statSync(path.join(this.s.downloadDir, f)).size }));
      }
      if (spec.afterWait) await sleep(spec.afterWait);
    } catch (e) {
      step.outcome = 'failed'; step.reason = '执行点击/等待失败：' + e.message;
    }
    this.s.currentStep = null;
    step.durationMs = Date.now() - t0;
    let after;
    try { after = await this.snap(); } catch (e) { after = null; step.outcome = 'failed'; step.reason = (step.reason || '') + ' 快照失败：' + e.message; }
    if (after) {
      step.after = { state: after.state, flags: after.flags, dialogs: after.dialogs, errors: after.errors, textHead: after.textHead };
      step.domChanged = before.hash !== after.hash;
      step.change = {
        text: before.textHash !== after.textHash, input: before.inputHash !== after.inputHash,
        dialogs: before.dialogs.join(',') !== after.dialogs.join(','),
        panel: before.flags.page !== after.flags.page, flags: JSON.stringify(before.flags) !== JSON.stringify(after.flags),
        state: JSON.stringify(before.state) !== JSON.stringify(after.state),
      };
      step.newErrors = (after.errors || []).filter((x) => !(before.errors || []).includes(x));
      step.newWarnings = (after.warnings || []).filter((x) => !(before.warnings || []).includes(x));
      for (const [k, v] of Object.entries(after.notices || {})) if ((before.notices || {})[k] !== v) step.noticesAfter[k] = v;
      step.fusionMsg = after.fusionMsgText || '';
      if (step.outcome !== 'failed') {
        const c = this.classify(spec, step, before, after);
        step.outcome = c.outcome; step.reason = c.reason + (spec.note ? '；' + spec.note : '');
        if (step.outcome === 'passed' && spec.until && step.untilMet === false) {
          step.outcome = 'failed';
          step.reason = '等待条件超时（until 未满足）：' + spec.until + '；' + step.reason;
        }
        if (step.outcome === 'passed' && spec.expectDownload && step.downloads.length === 0) {
          step.outcome = 'failed'; step.reason = '未捕获到浏览器下载事件（downloadWillBegin）';
        }
        if (step.outcome === 'passed' && spec.expectFileChooser && step.fileChoosers.length === 0) {
          step.outcome = 'failed'; step.reason = '未捕获到文件选择器事件（Page.fileChooserOpened）';
        }
      }
    }
    // 清理新开标签页
    if (step.newTargets.length) {
      for (const t of step.newTargets) { try { await this.s.send('Target.closeTarget', { targetId: t.targetId }); } catch (e) { /* ignore */ } this.s.knownTargets.delete(t.targetId); }
    }
    // 更新覆盖
    if (step.target) {
      if (!this.occurrences.has(occ)) {
        this.occurrences.set(occ, { occKey: occ, typeKey: center0.item.typeKey, id: center0.item.id, text: center0.item.label, aria: center0.item.aria, tag: center0.item.tag, data: center0.item.data, dialog: center0.item.dialog, states: new Set(), disabledIn: new Set(), clicked: 0, failed: 0, dead: 0, skipped: 0, steps: [] });
      }
      if (!this.types.has(center0.item.typeKey)) {
        this.types.set(center0.item.typeKey, { typeKey: center0.item.typeKey, id: center0.item.id, text: center0.item.label, tag: center0.item.tag, occurrences: new Set(), states: new Set(), steps: [] });
      }
      const o = this.occurrences.get(occ);
      o.steps.push(step.seq);
      if (step.clicked) o.clicked++;
      if (step.outcome === 'failed') o.failed++;
      if (step.outcome === 'dead') o.dead++;
      if (step.outcome === 'skipped') o.skipped++;
      const t = this.types.get(center0.item.typeKey);
      t.occurrences.add(occ);
      t.steps.push(step.seq);
    }
    this.steps.push(step);
    const icon = { passed: 'OK  ', failed: 'FAIL', dead: 'DEAD', skipped: 'SKIP', unavailable: 'MISS', blocked: 'BLOCK' }[step.outcome] || step.outcome;
    console.log(`  [${icon}] #${step.seq} ${this.activeScenario}/${step.name} (${occ}) ${step.durationMs}ms ${step.reason}`);
    return step;
  }
}

/* ============================================================
 * 场景巡回
 * ============================================================ */
async function scenarioHomeTabs(A) {
  const S = 'home';
  await A.loadHome();
  await A.remember('home-initial');
  await A.shot('01_home_initial');
  if (A.mode === 'temp') {
    // 模拟/离线警示条里的“配置模型”入口只在未配置真模型时出现
    await A.act({ scenario: S, name: '演示提示-配置模型', loc: { sel: '#demoNotice [data-go="settings"]' }, onlyTemp: true, until: "document.body.dataset.page === 'settings' && document.getElementById('setModel').value !== ''", maxWait: 8000 });
    await A.remember('settings-from-demo-notice');
    await A.loadHome();
  }

  // 顶部与初始首页按钮
  await A.act({ scenario: S, name: '导航折叠', loc: { id: 'navToggle' }, expectNoChange: false });
  await A.act({ scenario: S, name: '导航展开', loc: { id: 'navToggle' }, expectNoChange: false });
  await A.act({ scenario: S, name: '使用帮助', loc: { id: 'help' }, until: "document.getElementById('guide').open", expectNoChange: false });
  await A.remember('dialog-guide');
  await A.act({ scenario: S, name: '帮助-关闭图标', loc: { sel: '#guide [data-close][aria-label]' }, until: "!document.getElementById('guide').open" });
  await A.act({ scenario: S, name: '使用帮助(再次打开)', loc: { id: 'help' }, until: "document.getElementById('guide').open" });
  await A.act({ scenario: S, name: '帮助-知道了', loc: { type: 'text:知道了', dialog: 'guide' }, until: "!document.getElementById('guide').open" });
  await A.act({ scenario: S, name: '高级设置', loc: { id: 'advancedBtn' }, until: "document.getElementById('advanced').open" });
  await A.remember('dialog-advanced');
  await A.act({
    scenario: S, name: '高级设置-恢复默认', loc: { id: 'defaults' },
    prep: async (aud) => { await aud.fill('#observedAt', '2026-12-20T10:00:00'); await aud.fill('#sensorEvents', '[{"sensor_id":"r860","type":"gas_detector","value":"alarm"}]'); await aud.setCheck('#noRules', true); },
    until: "document.getElementById('observedAt').value==='' && document.getElementById('sensorEvents').value==='' && !document.getElementById('noRules').checked",
  });
  await A.act({ scenario: S, name: '高级设置-关闭图标', loc: { sel: '#advanced .dialog-head [data-close]' }, until: "!document.getElementById('advanced').open" });
  await A.act({ scenario: S, name: '高级设置(再次打开)', loc: { id: 'advancedBtn' }, until: "document.getElementById('advanced').open" });
  await A.act({ scenario: S, name: '高级设置-完成', loc: { type: 'text:完成', dialog: 'advanced' }, until: "!document.getElementById('advanced').open" });

  // 样例：换一组 / 6 个样例 / 替换 / 移除 / 拖拽区点击
  await A.act({ scenario: S, name: '换一组样例', loc: { id: 'swapSamples' }, until: "sampleGroup === 3" });
  await A.remember('home-samples-group2');
  await A.act({ scenario: S, name: '换一组样例(换回)', loc: { id: 'swapSamples' }, until: "sampleGroup === 0" });

  const samples = [
    ['个人防护', 'ppe_coat_02.png', 0], ['试剂管理', 'reagent_02.png', 0], ['热源操作', 'flammable_01.png', 0],
    ['液体洒漏', 'spill_02.png', 2], ['实验区饮食', 'food_03.png', 2], ['通道障碍', 'obstruction_01.png', 2],
  ];
  for (let i = 0; i < samples.length; i++) {
    const [label, fn, grp] = samples[i];
    if (i > 0) await A.loadHome();
    if (grp === 2) await A.act({ scenario: S, name: '换一组样例', loc: { id: 'swapSamples' }, until: 'sampleGroup === 3', optional: true });
    await A.act({ scenario: S, name: '样例：' + label, loc: { type: 'text:' + label }, until: "!!state.file && state.file.name === " + JSON.stringify(fn), maxWait: 8000 });
    if (i === 0) await A.remember('file-selected');
  }
  // 当前文件已选中：替换/打开文件选择器、移除
  await A.act({ scenario: S, name: '更换文件（文件选择器）', loc: { id: 'replaceFile' }, extraWait: 350, expectNoChange: true, expectFileChooser: true });
  await A.act({ scenario: S, name: '移除素材', loc: { id: 'removeFile' }, until: "!state.file" });
  await A.act({ scenario: S, name: '点击拖拽区（文件选择器）', loc: { id: 'dropzone' }, extraWait: 350, expectNoChange: true, expectFileChooser: true });

  // 运行分析：live 仅验证“未选素材”的校验；真实分析在 temp 场景
  await A.act({ scenario: S, name: '运行分析-未选素材校验', loc: { id: 'runBtn' }, allowError: /请先选择/, maxWait: 1500, minWait: 250 });
  if (A.mode === 'live') await A.loadHome();

  // 最近分析
  await A.act({ scenario: S, name: '最近分析', loc: { id: 'latestBtn' }, until: '!!(state.report && state.report.report_id)', maxWait: 12000 });
  await A.remember('report-loaded');
  await A.shot('02_home_report_loaded');

  await A.act({ scenario: S, name: '待复核 KPI → 事件复核', loc: { id: 'dutyReviewBtn' }, until: "document.body.dataset.page === 'events'", maxWait: 8000 });
  await A.remember('events-from-duty');
  await A.act({ scenario: S, name: '返回分析（顶部）', loc: { id: 'returnBtn' }, until: "document.body.dataset.page === 'result'" });
  await A.act({ scenario: S, name: '环境徽标 → 模型设置', loc: { id: 'modePill' }, until: "document.body.dataset.page === 'settings'", maxWait: 8000 });
  await A.remember('settings-via-pill');
  await A.act({ scenario: S, name: '返回分析（顶部）', loc: { id: 'returnBtn' }, until: "document.body.dataset.page === 'result'" });

  // 报告页内 data-go 入口
  await A.act({ scenario: S, name: '查看分析过程', loc: { sel: '#resultLinks [data-go="trace"]' }, until: "document.body.dataset.page === 'trace'" });
  await A.remember('trace-from-result');
  await A.act({ scenario: S, name: '返回分析（顶部）', loc: { id: 'returnBtn' }, until: "document.body.dataset.page === 'result'" });
  await A.act({ scenario: S, name: '查看报告', loc: { sel: '#resultLinks [data-go="report"]' }, until: "document.body.dataset.page === 'report'" });
  await A.remember('report-tab');
  await A.act({ scenario: S, name: '返回分析（顶部）', loc: { id: 'returnBtn' }, until: "document.body.dataset.page === 'result'" });
}

async function scenarioTabs(A) {
  const S = 'tabs';
  await A.loadHome();
  const tabs = [
    ['tab-trace', 'trace'], ['tab-report', 'report'], ['tab-events', 'events'], ['tab-inventory', 'inventory'],
    ['tab-bbox', 'bbox'], ['tab-feedback', 'feedback'], ['tab-versions', 'versions'], ['tab-settings', 'settings'],
    ['tab-result', 'result'],
  ];
  // 先按顺序全部真实点击；events/inventory/versions/settings 是异步加载，等对应状态/请求完成
  for (const [id, panel] of tabs) {
    const waits = {
      events: "document.body.dataset.page === 'events' && state.eventsLoaded === true && document.getElementById('eventSummary').innerText.indexOf('正在读取') < 0",
      inventory: "document.body.dataset.page === 'inventory' && (document.querySelectorAll('[data-inv-del]').length > 0 || document.getElementById('invList').innerText.indexOf('登记表还是空的') >= 0)",
      versions: "document.body.dataset.page === 'versions' && !!state.versionDetails && document.querySelectorAll('#versions .ver').length > 0",
      settings: "document.body.dataset.page === 'settings' && document.getElementById('setModel').value !== ''",
      bbox: "document.body.dataset.page === 'bbox'",
      feedback: "document.body.dataset.page === 'feedback'",
      trace: "document.body.dataset.page === 'trace'",
      report: "document.body.dataset.page === 'report'",
      result: "document.body.dataset.page === 'result'",
    };
    await A.act({ scenario: S, name: '切换 Tab：' + id, loc: { id }, until: waits[panel], maxWait: 10000 });
    await A.remember('tab-' + panel);
  }
}

async function scenarioDialogs(A) {
  const S = 'dialogs';
  await A.loadHome();

  // 接入指引
  await A.act({ scenario: S, name: '打开接入指引', loc: { id: 'openAiGuide' }, until: "document.getElementById('aiGuide').open && !!state.aiOverview && document.getElementById('aiGuideStatus').innerText.indexOf('正在检测') < 0", maxWait: 9000 });
  await A.remember('dialog-aiGuide');
  await A.shot('03_dialog_aiGuide');
  await A.act({ scenario: S, name: '接入指引-稍后再说', loc: { type: 'text:稍后再说', dialog: 'aiGuide' }, until: "!document.getElementById('aiGuide').open" });
  // 重新打开做其余按钮
  await A.act({ scenario: S, name: '打开接入指引(再次)', loc: { id: 'openAiGuide' }, until: "document.getElementById('aiGuide').open", maxWait: 6000 });
  await A.act({ scenario: S, name: '接入指引-关闭图标', loc: { sel: '#aiGuide .dialog-head [data-close]' }, until: "!document.getElementById('aiGuide').open" });
  await A.act({ scenario: S, name: '打开接入指引(预填Kimi)', loc: { id: 'openAiGuide' }, until: "document.getElementById('aiGuide').open", maxWait: 6000 });
  await A.act({ scenario: S, name: '接入指引-预填 Kimi K3.1 Pro', loc: { sel: '#aiGuide [data-ai-preset="kimicode"]' }, until: "document.body.dataset.page === 'settings' && document.getElementById('setProvider').value === 'kimicode'", maxWait: 8000 });
  await A.shot('04_settings_prefill_kimicode');
  await A.loadHome();
  await A.act({ scenario: S, name: '打开接入指引(预填CommandCode)', loc: { id: 'openAiGuide' }, until: "document.getElementById('aiGuide').open", maxWait: 6000 });
  await A.act({ scenario: S, name: '接入指引-预填 CommandCode', loc: { sel: '#aiGuide [data-ai-preset="commandcode"]' }, until: "document.body.dataset.page === 'settings' && document.getElementById('setProvider').value === 'commandcode'", maxWait: 8000 });
  await A.loadHome();
  await A.act({ scenario: S, name: '打开接入指引(去模型设置)', loc: { id: 'openAiGuide' }, until: "document.getElementById('aiGuide').open", maxWait: 6000 });
  await A.act({ scenario: S, name: '接入指引-去模型设置填写', loc: { id: 'aiGuideGoSettings' }, until: "document.body.dataset.page === 'settings'" });
  await A.loadHome();
  await A.act({ scenario: S, name: '打开接入指引(识别准确率)', loc: { id: 'openAiGuide' }, until: "document.getElementById('aiGuide').open", maxWait: 6000 });
  await A.act({ scenario: S, name: '接入指引-识别准确率/融合来源', loc: { id: 'aiGuideModelRef' }, until: "document.getElementById('modelRef').open && !!state.modelAccuracy && !!state.fusionSources && !state.gatewayLoading", maxWait: 25000 });
  await A.remember('dialog-modelRef');
  await A.shot('05_dialog_modelRef');
  await A.act({ scenario: S, name: 'modelRef-知道了', loc: { type: 'text:知道了', dialog: 'modelRef' }, until: "!document.getElementById('modelRef').open" });
  await A.loadHome();
  await A.act({ scenario: S, name: '打开接入指引(总览)', loc: { id: 'openAiGuide' }, until: "document.getElementById('aiGuide').open", maxWait: 6000 });
  await A.act({ scenario: S, name: '接入指引-查看 AI 透明总览', loc: { id: 'aiGuideOverview' }, until: "document.getElementById('aiOverview').open", maxWait: 6000 });
  await A.act({ scenario: S, name: '总览-知道了', loc: { type: 'text:知道了', dialog: 'aiOverview' }, until: "!document.getElementById('aiOverview').open" });

  // AI 透明总览
  await A.act({ scenario: S, name: '打开 AI 透明总览', loc: { id: 'openAiOverview' }, until: "document.getElementById('aiOverview').open && !!state.aiOverview", maxWait: 9000 });
  await A.remember('dialog-aiOverview');
  await A.shot('06_dialog_aiOverview');
  await A.act({ scenario: S, name: '总览-刷新快照', loc: { id: 'aiOverviewRefresh' }, until: "!document.getElementById('aiOverviewRefresh').disabled", extraWait: 250 });
  await A.act({ scenario: S, name: '总览-查看接入指引(正文按钮)', loc: { sel: '#aiOverviewBody [data-ai-open-guide]' }, until: "document.getElementById('aiGuide').open", maxWait: 6000, optional: true });
  await A.act({ scenario: S, name: '接入指引-稍后再说', loc: { type: 'text:稍后再说', dialog: 'aiGuide' }, until: "!document.getElementById('aiGuide').open", optional: true });
  await A.act({ scenario: S, name: '重新打开总览', loc: { id: 'openAiOverview' }, until: "document.getElementById('aiOverview').open", maxWait: 6000 });
  await A.act({ scenario: S, name: '总览-关闭图标', loc: { sel: '#aiOverview .dialog-head [data-close]' }, until: "!document.getElementById('aiOverview').open" });
  await A.act({ scenario: S, name: '打开总览(再开)', loc: { id: 'openAiOverview' }, until: "document.getElementById('aiOverview').open", maxWait: 6000 });
  await A.act({ scenario: S, name: '总览-接入视觉模型', loc: { id: 'aiOverviewGuide' }, until: "document.getElementById('aiGuide').open", maxWait: 6000 });
  await A.act({ scenario: S, name: '接入指引-关闭图标', loc: { sel: '#aiGuide .dialog-head [data-close]' }, until: "!document.getElementById('aiGuide').open", optional: true });
  await A.act({ scenario: S, name: '打开总览(去识别准确率)', loc: { id: 'openAiOverview' }, until: "document.getElementById('aiOverview').open", maxWait: 6000 });
  await A.act({ scenario: S, name: '总览-识别准确率/融合来源', loc: { id: 'aiOverviewModelRef' }, until: "document.getElementById('modelRef').open && !!state.modelAccuracy && !!state.fusionSources && !state.gatewayLoading", maxWait: 25000 });
  await A.act({ scenario: S, name: 'modelRef-关闭图标', loc: { sel: '#modelRef .dialog-head [data-close]' }, until: "!document.getElementById('modelRef').open" });
  await A.act({ scenario: S, name: '打开总览(去网关)', loc: { id: 'openAiOverview' }, until: "document.getElementById('aiOverview').open", maxWait: 6000 });
  await A.act({ scenario: S, name: '总览-模型网关/本地发现', loc: { id: 'aiOverviewGateway' }, until: "document.getElementById('modelRef').open && !!state.gatewayStatus && !state.gatewayLoading", maxWait: 25000 });
  await A.act({ scenario: S, name: 'modelRef-去模型设置', loc: { id: 'modelRefGoSettings' }, until: "document.body.dataset.page === 'settings' && !document.getElementById('modelRef').open" });
}

async function scenarioReport(A) {
  const S = 'report';
  A.activeScenario = S;
  await A.loadLatest();
  await A.shot('02b_report_from_latest');
  // 结果页里的 details/summary（技术详情 / 规则与案例依据 等）
  {
    const en0 = await A.s.evJSON('JSON.stringify(window.__uiAudit.enumerate())');
    const sums0 = en0.buttons.filter((b) => b.tag === 'summary');
    for (const b of sums0) {
      await A.act({ scenario: S, name: '展开 details：' + b.label.slice(0, 40), loc: { occ: b.occKey }, maxWait: 1500 });
    }
    await A.remember('report-result-details');
  }
  await A.act({ scenario: S, name: '切换 Tab：分析报告（有报告）', loc: { id: 'tab-report' }, until: "document.body.dataset.page === 'report'" });
  await A.remember('report-tab-loaded');
  await A.act({ scenario: S, name: '下载 Markdown 报告', loc: { id: 'dlMd' }, waitDownload: true, minWait: 500, expectNoChange: true, expectDownload: true });
  await A.act({ scenario: S, name: '下载 JSON 结果', loc: { id: 'dlJson' }, waitDownload: true, minWait: 500, expectNoChange: true, expectDownload: true });
  await A.act({
    scenario: S, name: '生成风险推演（示意）', loc: { id: 'twinBtn' }, write: true, minWait: 700, maxWait: 90000,
    until: "document.getElementById('twinBox').innerText.indexOf('推演中') < 0 && (!!document.querySelector('#twinBox img') || document.getElementById('twinBox').innerText.indexOf('失败') >= 0)",
  });
  await A.remember('report-twin');
  await A.shot('08_twin_result');
  await A.act({ scenario: S, name: '打开推演动画（GIF）', loc: { sel: '#twinBox a[href]' }, onlyTemp: true, minWait: 800, maxWait: 2500, expectNoChange: true });
  await A.act({ scenario: S, name: '切回场景分析', loc: { id: 'tab-result' }, until: "document.body.dataset.page === 'result'" });
  await A.remember('report-result-open');
}

async function scenarioFusion(A) {
  const S = 'fusion';
  A.activeScenario = S;
  await A.loadHome();
  await A.act({ scenario: S, name: '打开 AI 透明总览', loc: { id: 'openAiOverview' }, until: "document.getElementById('aiOverview').open && !!state.aiOverview", maxWait: 9000 });
  await A.act({
    scenario: S, name: '总览 → 识别准确率/融合来源', loc: { id: 'aiOverviewModelRef' }, minWait: 500, maxWait: 30000,
    until: "document.getElementById('modelRef').open && !!state.modelAccuracy && !!state.fusionSources && !!state.gatewayStatus && !state.gatewayLoading && !!document.querySelector('#gatewaySection .gw-route')",
  });
  await A.remember('dialog-modelRef-loaded');
  await A.shot('07_fusion_modelref');
  // 网关区“已排除 N 个” details
  const en = await A.s.evJSON('JSON.stringify(window.__uiAudit.enumerate())');
  const sums = en.buttons.filter((b) => b.tag === 'summary');
  for (const b of sums.slice(0, 4)) {
    await A.act({ scenario: S, name: '展开网关 details：' + b.label.slice(0, 30), loc: { occ: b.occKey }, maxWait: 1200 });
  }
  await A.act({
    scenario: S, name: '网关-刷新探测', loc: { id: 'gatewayRefresh' }, minWait: 800, maxWait: 90000,
    until: "!state.gatewayLoading && !!state.gatewayStatus && !document.getElementById('gatewayRefresh').disabled && document.getElementById('gatewayRefresh').innerText.indexOf('探测中') < 0",
  });
  await A.act({
    scenario: S, name: 'modelRef-刷新（准确率+融合+网关）', loc: { id: 'modelRefRefresh' }, minWait: 800, maxWait: 90000,
    until: "!document.getElementById('modelRefRefresh').disabled && !state.gatewayLoading && !!state.modelAccuracy && !!state.fusionSources && !!state.gatewayStatus",
  });
  await A.remember('fusion-after-refresh');

  const deep = (extra) => "state.fusionSources && (() => { const s = state.fusionSources.sources.find(x => x.name === 'deepseek_vlm'); return !!s && " + extra + "; })()";
  const user = (extra) => "state.fusionSources && (() => { const s = state.fusionSources.sources.find(x => x.name === 'user_model:openai:glm-4v-flash'); return !!s && " + extra + "; })()";
  await A.act({ scenario: S, name: '融合源：停用 deepseek_vlm', loc: { sel: '#modelRefBody [data-fusion-toggle="deepseek_vlm"]' }, write: true, minWait: 500, maxWait: 12000, until: deep("s.enabled === false") + " && !state.fusionBusy && !!state.fusionMsg && state.fusionMsg.text.indexOf('已停用') >= 0" });
  await A.act({ scenario: S, name: '融合源：启用 deepseek_vlm', loc: { sel: '#modelRefBody [data-fusion-toggle="deepseek_vlm"]' }, write: true, minWait: 500, maxWait: 12000, until: deep("s.enabled === true") + " && !state.fusionBusy && !!state.fusionMsg && state.fusionMsg.text.indexOf('已启用') >= 0" });
  await A.act({
    scenario: S, name: '融合源：保存权重 deepseek_vlm = 1.55', loc: { sel: '#modelRefBody [data-fusion-weight-save="deepseek_vlm"]' }, write: true, minWait: 500, maxWait: 12000,
    prep: async (a) => { await a.fill('#modelRefBody [data-fusion-weight="deepseek_vlm"]', '1.55'); },
    until: deep("Math.abs(Number(s.weight) - 1.55) < 1e-9") + " && !state.fusionBusy && !!state.fusionMsg && state.fusionMsg.text.indexOf('1.55') >= 0",
  });
  await A.act({ scenario: S, name: '融合源：停用 user_model:openai:glm-4v-flash', loc: { sel: '#modelRefBody [data-fusion-toggle="user_model:openai:glm-4v-flash"]' }, write: true, minWait: 500, maxWait: 12000, until: user("s.enabled === false") + " && !state.fusionBusy && !!state.fusionMsg && state.fusionMsg.text.indexOf('已停用') >= 0" });
  await A.act({ scenario: S, name: '融合源：启用 user_model:openai:glm-4v-flash', loc: { sel: '#modelRefBody [data-fusion-toggle="user_model:openai:glm-4v-flash"]' }, write: true, minWait: 500, maxWait: 12000, until: user("s.enabled === true") + " && !state.fusionBusy && !!state.fusionMsg && state.fusionMsg.text.indexOf('已启用') >= 0" });
  await A.remember('fusion-after-toggle');
  // 多次“回滚上次改动”直到回滚栈清空（恢复初始 9 路配置）
  for (let i = 0; i < 10; i++) {
    const avail = await A.s.ev("!!(state.fusionSources && state.fusionSources.backup_available)");
    if (!avail) break;
    const r = await A.act({
      scenario: S, name: '回滚上次改动' + (i ? ' #' + (i + 1) : ''), loc: { sel: '#modelRefBody [data-fusion-rollback]' }, write: true, minWait: 550, maxWait: 12000,
      until: "!state.fusionBusy && !!state.fusionMsg && state.fusionMsg.text.indexOf('已回滚') >= 0",
    });
    if (r.outcome !== 'passed') break;
  }
  await A.remember('fusion-after-rollback');
  await A.checkControl('融合配置多步回滚后恢复初始（deepseek 1.5/启用；user 0.3/启用；无待回滚）', async () => 'verify', "(() => { const s = state.fusionSources; if (!s) return false; const d = s.sources.find(x => x.name === 'deepseek_vlm'); const u = s.sources.find(x => x.name === 'user_model:openai:glm-4v-flash'); return !!d && d.enabled === true && Math.abs(Number(d.weight) - 1.5) < 1e-9 && !!u && u.enabled === true && Math.abs(Number(u.weight) - 0.3) < 1e-9 && !s.backup_available; })()");
  await A.act({ scenario: S, name: 'modelRef-知道了', loc: { type: 'text:知道了', dialog: 'modelRef' }, until: "!document.getElementById('modelRef').open" });
}

async function scenarioInventory(A) {
  const S = 'inventory';
  A.activeScenario = S;
  await A.loadHome();
  await A.act({ scenario: S, name: '切换 Tab：试剂登记', loc: { id: 'tab-inventory' }, until: "document.body.dataset.page === 'inventory' && (document.querySelectorAll('[data-inv-del]').length > 0 || document.getElementById('invList').innerText.indexOf('登记表还是空的') >= 0)", maxWait: 10000 });
  await A.remember('inventory-loaded');
  await A.act({ scenario: S, name: '登记/更新-空名称校验', loc: { id: 'invAdd' }, maxWait: 1500 });
  await A.act({
    scenario: S, name: '登记/更新-r860测试试剂', loc: { id: 'invAdd' }, write: true, minWait: 500, maxWait: 12000,
    prep: async (a) => {
      await a.fill('#invName', 'r860测试试剂'); await a.fill('#invStorage', 'R860-TEMP'); await a.fill('#invAliases', 'r860test,audit');
      await a.fill('#invBy', 'r860-audit'); await a.fill('#invNote', 'r860 点击审计临时副本测试，请忽略');
    },
    until: "document.getElementById('invMsg').innerText.indexOf('已登记 r860测试试剂') >= 0",
  });
  await A.remember('inventory-after-add');
  await A.shot('09_inventory_after_add');
  await A.act({
    scenario: S, name: '删除-r860测试试剂', loc: { sel: '[data-inv-del="r860测试试剂"]' }, write: true, minWait: 500, maxWait: 12000,
    until: "!document.querySelector('[data-inv-del=\"r860测试试剂\"]') && document.getElementById('invMsg').innerText.indexOf('已删除 r860测试试剂') >= 0",
  });
  await A.remember('inventory-after-delete');
}

async function scenarioEvents(A) {
  const S = 'events';
  A.activeScenario = S;
  const E1 = 'evt_7dd94fb321e950158798426a', E2 = 'evt_aff5180c6e095b0e92e81ada';
  const evReady = "document.body.dataset.page === 'events' && state.eventsLoaded === true && document.getElementById('eventSummary').innerText.indexOf('正在读取') < 0";
  await A.loadHome();
  await A.act({ scenario: S, name: '切换 Tab：事件复核', loc: { id: 'tab-events' }, until: evReady, maxWait: 10000 });
  await A.remember('events-loaded');
  await A.shot('10_events_loaded');
  await A.act({ scenario: S, name: '刷新事件', loc: { id: 'refreshEvents' }, minWait: 450, maxWait: 6000 });
  // 详情 → 打开对应识别结果
  await A.act({ scenario: S, name: '查看详情（' + E1 + '）', loc: { sel: '[data-event-open="' + E1 + '"]' }, until: "state.selectedEvent && state.selectedEvent.event_id === '" + E1 + "' && document.getElementById('eventDetail').style.display === 'block'", maxWait: 8000 });
  await A.remember('event-detail');
  await A.shot('11_event_detail');
  await A.act({ scenario: S, name: '打开对应识别结果', loc: { id: 'openEventReport' }, until: "document.body.dataset.page === 'result' && !!state.report && state.report.sample_id === 'synth_ppe_missing_02'", maxWait: 12000 });
  await A.remember('report-from-event');
  // 详情 → 框选纠错
  await A.loadHome();
  await A.act({ scenario: S, name: '切换 Tab：事件复核', loc: { id: 'tab-events' }, until: evReady, maxWait: 10000 });
  await A.act({ scenario: S, name: '查看详情（' + E2 + '）', loc: { sel: '[data-event-open="' + E2 + '"]' }, until: "state.selectedEvent && state.selectedEvent.event_id === '" + E2 + "' && document.getElementById('eventDetail').style.display === 'block'", maxWait: 8000 });
  await A.act({ scenario: S, name: '框选纠正 YOLO 标签（详情按钮）', loc: { id: 'openEventBbox' }, until: "document.body.dataset.page === 'bbox' && !!state.report && state.report.sample_id === 'synth_ppe_missing_01'", maxWait: 12000 });
  await A.remember('bbox-from-event');

  // 写操作：详情确认 → 详情处置（同一条事件）→ 一键确认 → 一键驳回 → 改类型
  await A.loadHome();
  await A.act({ scenario: S, name: '切换 Tab：事件复核', loc: { id: 'tab-events' }, until: evReady, maxWait: 10000 });
  await A.act({ scenario: S, name: '查看详情（' + E1 + '）', loc: { sel: '[data-event-open="' + E1 + '"]' }, until: "state.selectedEvent && state.selectedEvent.event_id === '" + E1 + "' && document.getElementById('eventDetail').style.display === 'block'", maxWait: 8000 });
  await A.act({
    scenario: S, name: '保存复核结果-确认成立', loc: { id: 'submitEventReview' }, write: true, minWait: 500, maxWait: 12000,
    prep: async (a) => { await a.fill('#eventReviewer', 'r860-audit'); await a.fill('#eventNote', 'r860 点击审计：确认成立（隔离副本）'); },
    until: "state.selectedEvent && state.selectedEvent.event_id === '" + E1 + "' && state.selectedEvent.status === 'confirmed' && document.getElementById('eventReviewMsg').innerText.indexOf('已保存') >= 0",
  });
  await A.checkControl('事件详情-复核动作选 resolve 时显示处置记录必填框', async (a) => { const r = await a.select('#eventAction', 'resolve'); await sleep(150); return r; }, "getComputedStyle(document.getElementById('eventResolutionField')).display !== 'none'");
  await A.act({
    scenario: S, name: '保存复核结果-记录现场处置（resolve）', loc: { id: 'submitEventReview' }, write: true, minWait: 500, maxWait: 12000,
    prep: async (a) => { await a.fill('#eventNote', 'r860 点击审计：现场已处置（隔离副本）'); await a.fill('#eventResolution', 'r860 审计：已通知负责人并移离热源'); },
    until: "state.selectedEvent && state.selectedEvent.status === 'resolved' && document.getElementById('eventReviewMsg').innerText.indexOf('已保存') >= 0",
  });
  await A.remember('event-after-resolve');

  await A.loadHome();
  await A.act({ scenario: S, name: '切换 Tab：事件复核', loc: { id: 'tab-events' }, until: evReady, maxWait: 10000 });
  await A.act({ scenario: S, name: '一键复核：确认成立', loc: { sel: '[data-review-action="confirm"]' }, write: true, minWait: 500, maxWait: 10000, prep: async (a) => { await a.fill('#eventQuickReviewer', 'r860-audit'); }, until: "document.getElementById('eventQuickMsg').innerText.indexOf('已确认事件成立') >= 0" });
  await A.remember('event-after-quick-confirm');

  await A.loadHome();
  await A.act({ scenario: S, name: '切换 Tab：事件复核', loc: { id: 'tab-events' }, until: evReady, maxWait: 10000 });
  await A.act({ scenario: S, name: '一键复核：驳回误报', loc: { sel: '[data-review-action="reject"]' }, write: true, minWait: 500, maxWait: 10000, prep: async (a) => { await a.fill('#eventQuickReviewer', 'r860-audit'); }, until: "document.getElementById('eventQuickMsg').innerText.indexOf('已驳回') >= 0" });
  await A.remember('event-after-quick-reject');

  if (A.mode === 'temp') {
    await A.checkControl('事件复核-改类型下拉（写操作，temp）', async (a) => {
      await a.fill('#eventQuickReviewer', 'r860-audit'); await sleep(100);
      const sel = await a.select('[data-review-type]', 'food_or_drink');
      for (let i = 0; i < 80; i++) { if (await a.s.ev("document.getElementById('eventQuickMsg').innerText.indexOf('已修改风险类型') >= 0 || document.getElementById('eventQuickMsg').innerText.indexOf('未完成') >= 0")) break; await sleep(120); }
      return sel;
    }, "document.getElementById('eventQuickMsg').innerText.indexOf('已修改风险类型') >= 0 || document.getElementById('eventQuickMsg').innerText.indexOf('未完成') >= 0");
  }
  await A.loadHome();
  await A.act({ scenario: S, name: '切换 Tab：事件复核', loc: { id: 'tab-events' }, until: evReady, maxWait: 10000 });
  await A.remember('events-after-writes');
  await A.checkControl('事件复核-全部状态（取消“只看待复核队列”）显示历史记录', async (a) => { const r = await a.setCheck('#eventQueueOnly', false); await sleep(900); return r; }, "document.getElementById('eventQueueOnly').checked === false");
  await A.remember('events-all-status');
}

async function scenarioVersions(A) {
  const S = 'versions';
  A.activeScenario = S;
  const vReady = "document.body.dataset.page === 'versions' && !!state.versionDetails && document.querySelectorAll('#versions .ver').length > 0";
  await A.loadHome();
  await A.act({ scenario: S, name: '切换 Tab：策略版本', loc: { id: 'tab-versions' }, until: vReady, maxWait: 10000 });
  await A.remember('versions-loaded');
  await A.shot('12_versions');
  await A.act({ scenario: S, name: '晋升为当前策略（v0.5）', loc: { sel: '#versions [data-promote="v0.5"]' }, write: true, minWait: 600, maxWait: 15000, until: "state.currentVersion === 'v0.5' && !document.querySelector('#versions [data-promote=\"v0.5\"]')" });
  await A.remember('versions-after-promote');
  await A.loadHome();
  await A.act({ scenario: S, name: '切换 Tab：策略版本（晋升后）', loc: { id: 'tab-versions' }, until: vReady, maxWait: 10000 });
  const hasRestore = await A.s.ev("!!document.querySelector('#versions [data-rollback=\"v0.9-rules-fast\"]')");
  if (hasRestore) {
    await A.act({ scenario: S, name: '回滚到此版本（v0.9-rules-fast）', loc: { sel: '#versions [data-rollback="v0.9-rules-fast"]' }, write: true, minWait: 600, maxWait: 15000, until: "state.currentVersion === 'v0.9-rules-fast' && !document.querySelector('#versions [data-rollback=\"v0.9-rules-fast\"]')" });
  } else {
    await A.act({ scenario: S, name: '回滚到此版本（v0.9-rules-fast）', loc: { sel: '#versions [data-rollback="v0.9-rules-fast"]' }, write: true, optional: true });
  }
  await A.remember('versions-after-rollback');
  await A.checkControl('策略版本-晋升/回滚后回到 v0.9-rules-fast', async () => 'verify', "state.currentVersion === 'v0.9-rules-fast'");
}

async function scenarioBbox(A) {
  const S = 'bbox';
  A.activeScenario = S;
  await A.loadLatest();
  await A.act({
    scenario: S, name: '切换 Tab：框选纠错（有报告）', loc: { id: 'tab-bbox' }, maxWait: 12000,
    until: "document.body.dataset.page === 'bbox' && !!state.report && !!state.bboxNatural && document.getElementById('bboxImage').naturalWidth > 0 && getComputedStyle(document.getElementById('bboxEditor')).display !== 'none'",
  });
  await A.remember('bbox-loaded');
  await A.shot('13_bbox_loaded');
  const drag = async (a) => {
    await a.s.ev("document.getElementById('bboxImage').scrollIntoView({block:'center', inline:'center', behavior:'instant'}); 'ok'");
    await sleep(260);
    const r = await a.s.evJSON("JSON.stringify((() => { const r = document.getElementById('bboxImage').getBoundingClientRect(); return {x:r.left,y:r.top,w:r.width,h:r.height}; })())");
    const x1 = Math.round(r.x + r.w * 0.28), y1 = Math.round(r.y + r.h * 0.28), x2 = Math.round(r.x + r.w * 0.62), y2 = Math.round(r.y + r.h * 0.66);
    await a.s.send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: x1, y: y1, button: 'none' });
    await a.s.send('Input.dispatchMouseEvent', { type: 'mousePressed', x: x1, y: y1, button: 'left', buttons: 1, clickCount: 1 });
    for (let i = 1; i <= 6; i++) { await a.s.send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: Math.round(x1 + (x2 - x1) * i / 6), y: Math.round(y1 + (y2 - y1) * i / 6), button: 'left', buttons: 1 }); await sleep(35); }
    await a.s.send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: x2, y: y2, button: 'left', buttons: 0, clickCount: 1 });
    await sleep(220);
    return await a.s.ev('JSON.stringify(state.bbox)');
  };
  await A.checkControl('框选纠错-在画面上拖动鼠标生成 bbox', async (a) => await drag(a), "Array.isArray(state.bbox) && state.bbox.length === 4 && state.bbox[2] > state.bbox[0] && state.bbox[3] > state.bbox[1]");
  await A.act({ scenario: S, name: '清除框选', loc: { id: 'clearBbox' }, maxWait: 1500, prep: async (a) => { await drag(a); } });
  await A.act({
    scenario: S, name: '记录 YOLO 纠错（待确认）', loc: { id: 'submitBbox' }, write: true, minWait: 500, maxWait: 12000,
    prep: async (a) => { await drag(a); await a.fill('#bboxOriginal', 'goggles'); await a.fill('#bboxCorrected', 'face'); await a.fill('#bboxReviewer', 'r860-audit'); },
    until: "!!state.bboxCorrection && !!document.getElementById('approveBbox')",
  });
  await A.remember('bbox-correction-pending');
  await A.shot('14_bbox_pending');
  await A.act({ scenario: S, name: '确认并应用这条纠错', loc: { id: 'approveBbox' }, write: true, onlyTemp: true, minWait: 500, maxWait: 12000, until: "state.bboxCorrection && state.bboxCorrection.status === 'approved' && !document.getElementById('approveBbox') && document.getElementById('bboxResult').innerText.indexOf('已确认生效') >= 0" });
  await A.remember('bbox-approved');
  await A.shot('15_bbox_approved');
}

async function scenarioFeedback(A) {
  const S = 'feedback';
  A.activeScenario = S;
  await A.loadLatest();
  await A.act({ scenario: S, name: '切换 Tab：纠错反馈', loc: { id: 'tab-feedback' }, until: "document.body.dataset.page === 'feedback'" });
  await A.remember('feedback-loaded');
  await A.act({ scenario: S, name: '提交纠错-空说明校验', loc: { id: 'fbBtn' }, maxWait: 1500 });
  await A.act({
    scenario: S, name: '提交纠错并生成策略草案', loc: { id: 'fbBtn' }, write: true, minWait: 700, maxWait: 30000,
    prep: async (a) => { await a.fill('#fbNote', 'r860 点击审计：临时副本模拟纠错（请忽略）'); await a.select('#fbCorrect', 'reagent_management'); await a.select('#fbSeverity', 'low'); },
    until: "!!document.getElementById('promoteInline') || document.getElementById('fbResult').innerText.indexOf('失败') >= 0",
  });
  await A.remember('feedback-draft');
  await A.shot('16_feedback_draft');
  await A.act({
    scenario: S, name: '确认并晋升为草案版本（promoteInline）', loc: { id: 'promoteInline' }, write: true, onlyTemp: true, minWait: 800, maxWait: 8000,
    until: "state.currentVersion === (document.getElementById('promoteInline') ? document.getElementById('promoteInline').innerText.replace('确认并晋升为 ','') : '') || document.getElementById('fbResult').innerText.indexOf('失败') >= 0",
  });
  await A.remember('feedback-after-inline-promote');
  await A.act({ scenario: S, name: '切换 Tab：策略版本（反馈后）', loc: { id: 'tab-versions' }, until: "document.body.dataset.page === 'versions' && !!state.versionDetails", maxWait: 10000 });
  await A.remember('versions-after-feedback');
  await A.shot('17_versions_after_feedback');
}

async function scenarioAnalysis(A) {
  const S = 'analysis';
  A.activeScenario = S;
  if (A.mode !== 'temp') return; // live 上“运行分析”会调用外部模型并写报告，已在前一个场景验证未选素材的校验
  await A.loadHome();
  await A.act({ scenario: S, name: '选择样例：个人防护', loc: { type: 'text:个人防护' }, until: "!!state.file && state.file.name === 'ppe_coat_02.png'", maxWait: 8000 });
  const oldReport = await A.s.ev('state.report ? state.report.report_id : ""');
  await A.act({
    scenario: S, name: '运行分析（temp 模拟模式）', loc: { id: 'runBtn' }, write: true, minWait: 900, maxWait: 150000,
    until: "!!state.report && state.report.sample_id === 'ppe_coat_02' && !document.getElementById('runBtn').disabled && document.getElementById('progress').innerText.indexOf('分析中') < 0",
  });
  await A.remember('analysis-done');
  await A.shot('18_analysis_done');
  await A.checkControl('运行分析-生成新报告并渲染结果', async (a) => 'verify', "!!state.report && state.report.sample_id === 'ppe_coat_02' && state.report.report_id !== " + JSON.stringify(oldReport));
  await A.act({ scenario: S, name: '切换 Tab：分析报告（新报告）', loc: { id: 'tab-report' }, until: "document.body.dataset.page === 'report'" });
  await A.remember('report-tab-after-analysis');
}

async function scenarioSettings(A) {
  const S = 'settings';
  A.activeScenario = S;
  await A.loadHome();
  await A.act({ scenario: S, name: '切换 Tab：模型设置', loc: { id: 'tab-settings' }, until: "document.body.dataset.page === 'settings' && document.getElementById('setModel').value !== '' && document.getElementById('settingsVisionStatus').innerText.indexOf('正在检测') < 0", maxWait: 15000 });
  await A.remember('settings-loaded');
  await A.shot('19_settings');
  await A.act({ scenario: S, name: '设置-打开 AI 透明总览', loc: { id: 'settingsOpenAiOverview' }, until: "document.getElementById('aiOverview').open", maxWait: 8000 });
  await A.act({ scenario: S, name: '总览-关闭图标', loc: { sel: '#aiOverview .dialog-head [data-close]' }, until: "!document.getElementById('aiOverview').open" });
  await A.act({ scenario: S, name: '设置-识别准确率/融合来源', loc: { id: 'settingsOpenModelRef' }, until: "document.getElementById('modelRef').open && !!state.modelAccuracy && !!state.fusionSources && !!state.gatewayStatus && !state.gatewayLoading", maxWait: 30000, minWait: 500 });
  await A.remember('settings-modelref');
  await A.act({ scenario: S, name: 'modelRef-知道了', loc: { type: 'text:知道了', dialog: 'modelRef' }, until: "!document.getElementById('modelRef').open" });
  await A.act({ scenario: S, name: '设置-模型网关/本地模型发现', loc: { id: 'settingsOpenGateway' }, until: "document.getElementById('modelRef').open && !!state.gatewayStatus && !state.gatewayLoading && !!document.getElementById('gatewaySection')", maxWait: 30000, minWait: 500 });
  await A.act({ scenario: S, name: 'modelRef-知道了', loc: { type: 'text:知道了', dialog: 'modelRef' }, until: "!document.getElementById('modelRef').open" });
  await A.act({ scenario: S, name: '保存设置', loc: { id: 'saveSettings' }, write: true, minWait: 700, maxWait: 20000, until: "document.getElementById('settingsMsg').innerText.indexOf('设置已保存') >= 0 || document.getElementById('settingsMsg').innerText.indexOf('失败') >= 0" });
  await A.remember('settings-after-save');
  await A.act({ scenario: S, name: '测试连接（无 Key 校验）', loc: { id: 'testSettings' }, write: true, onlyTemp: true, allowError: /请先填写 API Key|连接失败/, minWait: 700, maxWait: 20000 });
  await A.checkControl('设置-服务商预设切到 Kimi 更新 base_url/model（不保存）', async (a) => { const r = await a.select('#setProvider', 'kimicode'); await sleep(200); return r; }, "document.getElementById('setModel').value === 'k3.1-pro' && document.getElementById('setBaseUrl').value.indexOf('api.kimi.com') >= 0");
  await A.remember('settings-after-controls');
}

/* ============================================================
 * 合并 & 报告
 * ============================================================ */
function mergeRuns(runs) {
  const types = new Map();
  const occurrences = new Map();
  const controls = new Map();
  const steps = [];
  for (const [mode, run] of Object.entries(runs)) {
    if (!run) continue;
    for (const st of run.steps) steps.push({ ...st, mode });
    for (const o of run.occurrences || []) {
      if (!occurrences.has(o.occKey)) occurrences.set(o.occKey, { ...o, modes: {}, steps: [] });
      const m = occurrences.get(o.occKey);
      m.states = [...new Set([...(m.states || []), ...(o.states || [])])];
      m.clicked = Math.max(m.clicked || 0, o.clicked || 0);
      m.modeClicked = m.modeClicked || {};
      m.modeClicked[mode] = o.clicked || 0;
      m.steps.push(...(o.steps || []).map((s) => ({ mode, seq: s })));
      m.disabledIn = [...new Set([...(m.disabledIn || []), ...(o.disabledIn || [])])];
    }
    for (const t of run.types || []) {
      if (!types.has(t.typeKey)) types.set(t.typeKey, { ...t, occurrences: [...t.occurrences], states: [...t.states], modes: {} });
      const tt = types.get(t.typeKey);
      tt.occurrences = [...new Set([...(tt.occurrences || []), ...(t.occurrences || [])])];
      tt.states = [...new Set([...(tt.states || []), ...(t.states || [])])];
      tt.modeClicked = tt.modeClicked || {};
      tt.modeClicked[mode] = (tt.modeClicked[mode] || 0) + (t.clicked || 0);
    }
    for (const c of run.controls || []) {
      controls.set(c.typeKey, { ...c, states: [...new Set([...(controls.get(c.typeKey)?.states || []), ...(c.states || [])])] });
    }
  }
  // 以 steps 为准校正 occurrence / type 的点击计数：
  // 覆盖“点击发生在该按钮首次被枚举之前”的边角（例如从接入指引跳到 AI 总览后先点“知道了”再枚举总览）。
  for (const st of steps) {
    const ok = st.target && st.target.occKey, tk = st.target && st.target.typeKey;
    if (!ok || !tk) continue;
    if (!occurrences.has(ok)) {
      occurrences.set(ok, { occKey: ok, typeKey: tk, id: st.target.id || '', text: st.target.label || '', aria: st.target.aria || '', tag: st.target.tag || '', data: st.target.data || {}, dialog: st.target.dialog || '', states: [], disabledIn: [], clicked: 0, failed: 0, dead: 0, skipped: 0, steps: [] });
    }
    if (!types.has(tk)) {
      types.set(tk, { typeKey: tk, id: st.target.id || '', text: st.target.label || '', tag: st.target.tag || '', occurrences: [], states: [], steps: [] });
    }
    const m = occurrences.get(ok), t = types.get(tk);
    if (!m.states.includes('clicked@' + st.mode)) m.states.push('clicked@' + st.mode);
    if (!t.occurrences.includes(ok)) t.occurrences.push(ok);
    if (!t.states.includes('clicked@' + st.mode)) t.states.push('clicked@' + st.mode);
    if (!m.steps.some((x) => x.mode === st.mode && x.seq === st.seq)) m.steps.push({ mode: st.mode, seq: st.seq });
    if (!t.steps.includes(st.seq)) t.steps.push(st.seq);
  }
  for (const o of occurrences.values()) {
    const os = steps.filter((s) => s.target && s.target.occKey === o.occKey);
    o.modeClicked = { live: os.filter((s) => s.mode === 'live' && s.clicked).length, temp: os.filter((s) => s.mode === 'temp' && s.clicked).length };
    o.clicked = o.modeClicked.live + o.modeClicked.temp;
    o.failed = os.filter((s) => s.outcome === 'failed').length;
    o.dead = os.filter((s) => s.outcome === 'dead').length;
    o.skipped = os.filter((s) => s.outcome === 'skipped').length;
  }
  for (const t of types.values()) {
    t.modeClicked = { live: 0, temp: 0 };
    for (const k of t.occurrences) { const o = occurrences.get(k); if (o) { t.modeClicked.live += o.modeClicked.live; t.modeClicked.temp += o.modeClicked.temp; } }
  }
  const occList = [...occurrences.values()];
  const typeList = [...types.values()];
  const mk = (mode) => {
    const ms = steps.filter((s) => s.mode === mode);
    return {
      totalSteps: ms.length,
      clickedSteps: ms.filter((s) => s.clicked).length,
      passed: ms.filter((s) => s.outcome === 'passed').length,
      failed: ms.filter((s) => s.outcome === 'failed').length,
      dead: ms.filter((s) => s.outcome === 'dead').length,
      skipped: ms.filter((s) => s.outcome === 'skipped').length,
      blocked: ms.filter((s) => s.outcome === 'blocked').length,
      unavailable: ms.filter((s) => s.outcome === 'unavailable').length,
      writesClicked: ms.filter((s) => s.clicked && s.write).length,
      writesSkipped: ms.filter((s) => s.write && s.outcome === 'skipped' && !s.clicked).length,
    };
  };
  const clickedOcc = occList.filter((o) => (o.modeClicked?.live || 0) + (o.modeClicked?.temp || 0) > 0);
  const clickedTypes = typeList.filter((t) => (t.modeClicked?.live || 0) + (t.modeClicked?.temp || 0) > 0 || t.occurrences.some((k) => (occurrences.get(k)?.modeClicked?.live || 0) + (occurrences.get(k)?.modeClicked?.temp || 0) > 0));
  const deadSteps = steps.filter((s) => s.outcome === 'dead');
  const failedSteps = steps.filter((s) => s.outcome === 'failed');
  const unclicked = occList.filter((o) => !((o.modeClicked?.live || 0) + (o.modeClicked?.temp || 0)));
  return {
    steps: undefined, types: typeList, occurrences: occList, controls: [...controls.values()],
    totals: {
      types: typeList.length, occurrences: occList.length, controlTypes: controls.size,
      clickedTypes: clickedTypes.length, clickedOccurrences: clickedOcc.length,
      live: mk('live'), temp: mk('temp'), allSteps: steps.length,
      deadSteps: deadSteps.length, failedSteps: failedSteps.length,
      unclickedOccurrences: unclicked.length,
    },
    deadSteps, failedSteps,
    unclicked: unclicked.map((o) => ({ occKey: o.occKey, typeKey: o.typeKey, text: o.text, disabledIn: o.disabledIn, states: o.states })),
  };
}

function summarizeRun(A, mode) {
  const steps = A.steps;
  const types = [...A.types.values()].map((t) => ({
    typeKey: t.typeKey, id: t.id, text: t.text, tag: t.tag, occurrences: [...t.occurrences], states: [...t.states],
    clicked: [...t.occurrences].filter((k) => (A.occurrences.get(k)?.clicked || 0) > 0).length,
    steps: t.steps,
  }));
  const occurrences = [...A.occurrences.values()].map((o) => ({ ...o, states: [...o.states], disabledIn: [...o.disabledIn] }));
  return {
    mode, base: A.base, startedAt: A.startedAt, endedAt: new Date().toISOString(),
    engine: A.s.engine,
    states: A.states, steps, types, occurrences,
    controls: [...A.controls.values()].map((c) => ({ ...c, states: [...c.states] })),
    controlChecks: A.controlChecks,
    bootErrors: A.s.bootErrors,
    shots: A.shots,
    summary: {
      totalSteps: steps.length,
      clicked: steps.filter((s) => s.clicked).length,
      passed: steps.filter((s) => s.outcome === 'passed').length,
      failed: steps.filter((s) => s.outcome === 'failed').length,
      dead: steps.filter((s) => s.outcome === 'dead').length,
      skipped: steps.filter((s) => s.outcome === 'skipped').length,
      blocked: steps.filter((s) => s.outcome === 'blocked').length,
      unavailable: steps.filter((s) => s.outcome === 'unavailable').length,
    },
  };
}

/* ============================================================
 * 主流程
 * ============================================================ */
const HASH_FILES = [
  'configs/fusion_sources.json', 'configs/model_registry.json', 'configs/llm_config.json', 'configs/strategy_current.json',
  'configs/fusion_sources_audit.jsonl', 'memory/lab_inventory.json', 'memory/yolo_corrections.json', 'memory/cases.json',
  'reports/events.sqlite3', 'reports/review_queue.jsonl', 'reports/latest.json',
];
function hashLive() {
  const out = {};
  for (const rel of HASH_FILES) {
    const p = path.join(ROOT, rel);
    try { out[rel] = crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex').slice(0, 16); } catch (e) { out[rel] = 'missing'; }
  }
  try {
    out['reports/sessions'] = crypto.createHash('sha256').update(fs.readdirSync(path.join(ROOT, 'reports', 'sessions')).sort().map((f) => f + ':' + fs.statSync(path.join(ROOT, 'reports', 'sessions', f)).size).join('|')).digest('hex').slice(0, 16);
  } catch (e) { out['reports/sessions'] = 'missing'; }
  return out;
}

async function runOne(mode) {
  const isLive = mode === 'live';
  const session = new BrowserSession({ mode, base: isLive ? LIVE : TEMP, port: isLive ? 9631 : 9632, downloadDir: path.join(TMP_BASE, 'downloads_' + mode) });
  console.log('\n=== [' + mode + '] ' + session.base + ' ===');
  const A = new Audit(session, { mode });
  A.base = session.base; A.startedAt = new Date().toISOString();
  await session.start();
  console.log('  engine=' + session.engine.browser);
  try {
    if (want('home')) await scenarioHomeTabs(A);
    else await A.loadHome();
    if (want('tabs')) await scenarioTabs(A);
    if (want('dialogs')) await scenarioDialogs(A);
    if (want('report')) await scenarioReport(A);
    if (want('fusion')) await scenarioFusion(A);
    if (want('inventory')) await scenarioInventory(A);
    if (want('events')) await scenarioEvents(A);
    if (want('versions')) await scenarioVersions(A);
    if (want('bbox')) await scenarioBbox(A);
    if (want('feedback')) await scenarioFeedback(A);
    if (want('analysis')) await scenarioAnalysis(A);
    if (want('settings')) await scenarioSettings(A);
  } catch (e) {
    console.error('  [tour abort] ' + (e && e.stack || e));
    A.abortError = String(e && e.stack || e);
  } finally {
    A.endedAt = new Date().toISOString();
    const run = summarizeRun(A, mode);
    run.abortError = A.abortError || '';
    run.bootErrors = session.bootErrors;
    await session.close();
    return run;
  }
}

// 说明：场景函数在下方定义（函数声明提升，可在上方调用）
async function main() {
  if (MODE !== 'merge') {
    fs.mkdirSync(SHOT_DIR, { recursive: true });
  }
  fs.mkdirSync(TMP_BASE, { recursive: true });
  if (MODE === 'merge') {
    const liveFile = arg('live-file', path.join(QA_DIR, '_live_r860.json'));
    const tempFile = arg('temp-file', path.join(QA_DIR, '_temp_r860.json'));
    const runs = { live: JSON.parse(fs.readFileSync(liveFile, 'utf8')).runs.live, temp: JSON.parse(fs.readFileSync(tempFile, 'utf8')).runs.temp };
    const merged = mergeRuns(runs);
    const payload = {
      meta: {
        audit: 'UI_CLICK_AUDIT_r860', generatedAt: new Date().toISOString(), viewport: VIEWPORT, edge: EDGE, mode: 'merge',
        live: LIVE, temp: TEMP, mergedFrom: { live: path.basename(liveFile), temp: path.basename(tempFile) },
        note: 'live 只做非破坏性点击；写数据按钮在隔离副本 temp 上真点；live 的 write skipped 属预期。',
      },
      runs, merged,
      findings: AUDIT_FINDINGS, deadButtons: [], errorInventory: ERROR_INVENTORY,
    };
    fs.writeFileSync(OUT_JSON, JSON.stringify(payload, null, 2), 'utf8');
    console.log('WROTE ' + OUT_JSON);
    console.log('TOTALS ' + JSON.stringify(merged.totals));
    if (merged.deadSteps.length) console.log('DEAD: ' + merged.deadSteps.map((s) => '#' + s.seq + ' ' + s.name + ' [' + s.target.occKey + '] ' + s.reason).join('\n      '));
    if (merged.failedSteps.length) console.log('FAILED: ' + merged.failedSteps.map((s) => '#' + s.seq + ' ' + s.name + ' [' + s.target?.occKey + '] ' + s.reason).join('\n        '));
    return;
  }
  const before = hashLive();
  const runs = {};
  if (MODE === 'all' || MODE === 'live') {
    runs.live = await runOne('live');
    const afterLive = hashLive();
    const changed = Object.keys(before).filter((k) => before[k] !== afterLive[k]);
    runs.live.dataHash = { before, after: afterLive, changed };
    runs.live.liveWrites = runs.live.steps.filter((s) => s.mode === 'live' && s.clicked && s.write).length;
    runs.live.nonGetRequests = runs.live.steps.flatMap((s) => (s.network || []).filter((n) => n.method && n.method !== 'GET' && n.method !== 'HEAD').map((n) => ({ method: n.method, url: n.url, seq: s.seq, name: s.name })));
    console.log('  live data changed: ' + (changed.length ? changed.join(', ') : 'none'));
    console.log('  live non-GET requests: ' + runs.live.nonGetRequests.length);
  }
  if (MODE === 'all' || MODE === 'temp') {
    runs.temp = await runOne('temp');
  }
  const merged = mergeRuns(runs);
  const payload = {
    meta: {
      audit: 'UI_CLICK_AUDIT_r860', generatedAt: new Date().toISOString(),
      viewport: VIEWPORT, edge: EDGE, mode: MODE,
      live: LIVE, temp: TEMP,
      note: 'live 只做非破坏性点击；写数据按钮在隔离副本 temp 上真点；live 若显示 skipped/write 属预期。',
      only: ONLY,
    },
    runs,
    merged,
    findings: AUDIT_FINDINGS, deadButtons: [], errorInventory: ERROR_INVENTORY,
  };
  fs.writeFileSync(OUT_JSON, JSON.stringify(payload, null, 2), 'utf8');
  console.log('\nWROTE ' + OUT_JSON);
  console.log('TOTALS ' + JSON.stringify(merged.totals));
  if (merged.deadSteps.length) console.log('DEAD: ' + merged.deadSteps.map((s) => '#' + s.seq + ' ' + s.name + ' [' + s.target.occKey + '] ' + s.reason).join('\n      '));
  if (merged.failedSteps.length) console.log('FAILED: ' + merged.failedSteps.map((s) => '#' + s.seq + ' ' + s.name + ' [' + s.target?.occKey + '] ' + s.reason).join('\n        '));
}

await main();
