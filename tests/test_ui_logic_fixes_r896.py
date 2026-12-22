"""r896 UI P1 逻辑修复回归：UI2-01 / UI3-01 / UI3-03 / UI3-04 /
UI4-01 / UI4-02 / UI4-03 / UI4-17 / UI4-19。

只用 ui/index.html 源码做两类断言：
- 静态断言：函数之间确实按约定接线、没有旧的危险语句；
- Node 纯函数/DOM 桩运行：把对应函数从 HTML 中抽出来，塞进最小 DOM/api 桩里跑行为。
不需要 Flask、浏览器、联网或真实数据。
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")


# --------------------------------------------------------------------------- helpers
def _fn(name: str) -> str:
    """把 ^function NAME( 起到下一个顶层声明之前的源码切出来（本文件函数都是列 0 起）。"""
    pat = re.compile(rf"(?m)^(?:async\s+)?function\s+{re.escape(name)}\s*\(")
    m = pat.search(HTML)
    assert m, f"ui/index.html 缺少函数 {name}"
    rest = HTML[m.end():]
    nxt = re.search(r"(?m)^(?=(?:async\s+)?function\s|const\s|let\s|var\s|/\*)", rest)
    end = m.end() + (nxt.start() if nxt else len(rest))
    return HTML[m.start():end].rstrip() + "\n"


def _node() -> str | None:
    exe = shutil.which("node")
    if exe:
        return exe
    bundled = Path(r"C:\Users\25486\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe")
    return str(bundled) if bundled.is_file() else None


def _run_node(tmp_path: Path, script: str) -> None:
    node = _node()
    if node is None:
        pytest.skip("node 不可用，跳过 UI 行为断言")
    path = tmp_path / "ui_logic_case.cjs"
    path.write_text("'use strict';\n" + script, encoding="utf-8")
    out = subprocess.run([node, str(path)], capture_output=True, text=True,
                         encoding="utf-8", timeout=40)
    assert out.returncode == 0, (out.stdout or "") + (out.stderr or "")


_EL_PRELUDE = r"""
const assert = require('node:assert/strict');
const __els = {};
function __el(id, extra) {
  const node = Object.assign({
    id, innerHTML: '', textContent: '', hidden: false, disabled: false, tabIndex: 0,
    style: {}, value: '', children: [],
    classList: { add() {}, remove() {}, toggle() {}, contains() { return false; } },
    setAttribute() {}, removeAttribute() {}, focus() {}, appendChild() {}, addEventListener() {},
  }, extra || {});
  return node;
}
global.$ = (id) => __els[id] || (__els[id] = __el(id));
global.esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => (
  { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
"""


# --------------------------------------------------------------------------- UI2-01
def test_ui2_01_duty_alerts_not_from_filtered_event_array():
    duty = _fn("renderDutyOverview")
    load = _fn("loadEvents")
    assert "state.events.filter" not in duty, "值班总览不得再从筛选后的 state.events 过滤告警"
    assert "state.dutyAlerts" in duty
    assert "loadDutyAlertCount()" in load, "loadEvents 必须刷新全库告警计数"
    counter = _fn("loadDutyAlertCount")
    # R2-UI2-01：改读服务端全库 SQL 聚合端点，不再把截断的 /api/events 单页当全库。
    assert "/api/events/duty-alert-count" in counter
    assert "state.dutyAlertsError" in counter
    assert "duty_alert_count" in counter
    # 失败不得把 old 值改成 0；只有成功才覆盖 dutyAlerts。
    assert "state.dutyAlerts = n" in counter


def test_ui2_01_global_count_survives_filter_and_error(tmp_path):
    script = _EL_PRELUDE + "\n" + _fn("dutyAlertEvent") + "\n" + _fn("loadDutyAlertCount") + "\n" + _fn("renderDutyOverview") + r"""
const st = {
  live: true, queueCount: 0, eventsError: '', report: null, events: [],
  dutyAlerts: null, dutyAlertsError: '', dutyAlertsSeq: 0, real: false,
};
global.state = st;
global.reportReviewCount = () => 0;
let apiImpl = async () => ({ ok: true, duty_alert_count: 1, count: 1 });
global.api = (...a) => apiImpl(...a);
(async () => {
  await loadDutyAlertCount();
  assert.equal(st.dutyAlerts, 1);
  assert.equal($('dutyAlerts').textContent, '1');
  assert.match($('dutyAlertNote').textContent, /全库/);

  // 模拟用户把事件页筛成空结果：总览计数不得跟着变 0。
  st.events = [];
  renderDutyOverview();
  assert.equal($('dutyAlerts').textContent, '1');
  assert.notEqual($('dutyAlertNote').textContent, '当前没有需关注告警');

  // 后续刷新失败：保留上次读数 + 明示可能过期。
  apiImpl = async () => { throw new Error('boom'); };
  await loadDutyAlertCount();
  assert.equal(st.dutyAlerts, 1);
  assert.equal(st.dutyAlertsError, 'boom');
  assert.equal($('dutyAlerts').textContent, '1');
  assert.match($('dutyAlertNote').textContent, /过期/);

  // 从一开始就失败：显示 —，不得显示 0。
  st.dutyAlerts = null;
  st.dutyAlertsError = '';
  await loadDutyAlertCount();
  assert.equal($('dutyAlerts').textContent, '—');
  assert.match($('dutyAlertNote').textContent, /失败/);
})().catch((e) => { console.error(e && e.stack || e); process.exit(1); });
"""
    _run_node(tmp_path, script)


# --------------------------------------------------------------------------- UI3-01
def test_ui3_01_rejected_file_clears_previous_selection(tmp_path):
    setfile = _fn("setFile")
    assert setfile.count("resetFileSelection();") >= 3, "三个拒绝分支（类型/空/超大）都要清旧选择"
    script = _EL_PRELUDE + r"""
const st = { file: null };
global.state = st;
let cleared = 0, errs = [], media = [];
global.resetFileSelection = () => { cleared += 1; st.file = null; };
global.showResultError = (m) => errs.push(m);
global.showMedia = (f) => { media.push(f); st.file = f; };
global.clearReport = () => {};
""" + _fn("setFile") + r"""
st.file = { name: 'a.png', size: 100 };
setFile({ name: 'a.txt', size: 10 });
assert.equal(cleared, 1); assert.equal(st.file, null); assert.equal(errs.length, 1);

st.file = { name: 'a.png', size: 100 };
setFile({ name: 'a.png', size: 0 });
assert.equal(cleared, 2); assert.equal(st.file, null);

st.file = { name: 'a.png', size: 100 };
setFile({ name: 'a.png', size: 64 * 1024 * 1024 });
assert.equal(cleared, 3); assert.equal(st.file, null);

st.file = { name: 'a.png', size: 100 };
setFile({ name: 'a.png', size: 100 });
assert.equal(cleared, 3); assert.equal(st.file.name, 'a.png'); assert.equal(media.length, 1);
console.log(JSON.stringify({ ok: true, errs }));
"""
    _run_node(tmp_path, script)


# --------------------------------------------------------------------------- UI3-03
def test_ui3_03_guide_test_waits_for_settings_load(tmp_path):
    assert "setTimeout(() => { saveSettings(true); }, 260)" not in HTML
    run = _fn("runConnectionTestFromGuide")
    assert "await loadSettings()" in run
    assert "setTimeout" not in run
    load = _fn("loadSettings")
    assert "return false;" in load and "return true;" in load
    script = _EL_PRELUDE + r"""
const st = { live: true };
global.state = st;
const calls = [];
let resolveLoad;
let loadCalls = 0;
let loadResult = true;
global.selectTab = () => {};
global.closeAiGuide = () => {};
global.loadSettings = () => {
  loadCalls += 1;
  return new Promise((resolve) => { resolveLoad = () => resolve(loadResult); });
};
global.saveSettings = async (testOnly) => { calls.push(testOnly); };
""" + _fn("runConnectionTestFromGuide") + r"""
(async () => {
  const p = runConnectionTestFromGuide();
  assert.equal(calls.length, 0, 'loadSettings 未返回前不得发 settings/test');
  assert.equal($('testSettings').disabled, true);
  resolveLoad();
  await p;
  assert.deepEqual(calls, [true]);
  assert.equal($('testSettings').disabled, false);

  loadResult = false;
  const p2 = runConnectionTestFromGuide();
  resolveLoad();
  await p2;
  assert.deepEqual(calls, [true], 'loadSettings 失败时不得盲发测试');
  assert.equal($('testSettings').disabled, false);
})().catch((e) => { console.error(e && e.stack || e); process.exit(1); });
"""
    _run_node(tmp_path, script)


# --------------------------------------------------------------------------- UI3-04
def test_ui3_04_invalid_bbox_input_nullifies_state(tmp_path):
    script = _EL_PRELUDE + r"""
const st = { bboxNatural: { width: 100, height: 100 }, bbox: [1, 1, 10, 10],
             bboxDrawing: true, bboxStart: {} };
global.state = st;
const setCalls = [];
let clearCalls = 0;
global.setBbox = (box) => { setCalls.push(box); st.bbox = box; };
global.clearBbox = () => { clearCalls += 1; st.bbox = null; };
""" + _fn("updateBboxFromInputs") + r"""
function vals(x1, y1, x2, y2) {
  $('bboxX1').value = x1; $('bboxY1').value = y1; $('bboxX2').value = x2; $('bboxY2').value = y2;
}
// X2 <= X1：不得留下旧 bbox 让提交把旧框发走
vals('50', '10', '40', '50');
updateBboxFromInputs();
assert.equal(st.bbox, null);
assert.match($('bboxHint').textContent, /X2 > X1/);
assert.equal(setCalls.length, 0);

// 超界
st.bbox = [1, 1, 10, 10];
vals('0', '0', '101', '50');
updateBboxFromInputs();
assert.equal(st.bbox, null);
assert.match($('bboxHint').textContent, /超出原图范围/);

// 非数字
st.bbox = [1, 1, 10, 10];
vals('a', '0', '10', '10');
updateBboxFromInputs();
assert.equal(st.bbox, null);
assert.match($('bboxHint').textContent, /有效数字/);

// 合法值仍走 setBbox
vals('0', '0', '10', '10');
updateBboxFromInputs();
assert.equal(setCalls.length, 1);
assert.deepEqual(setCalls[0], [0, 0, 10, 10]);
console.log(JSON.stringify({ ok: true, clearCalls }));
"""
    _run_node(tmp_path, script)


# --------------------------------------------------------------------------- UI4-01
def test_ui4_01_analysis_failed_never_shows_completed():
    report = _fn("renderReport")
    assert "const failed = !!(data.analysis_failed || data.summary?.analysis_failed);" in report
    assert "} else if (failed) {" in report
    assert report.count("分析已完成") == 1
    assert report.index("分析已完成") > report.index("} else if (failed) {")
    finish = _fn("finishReport")
    assert "const failed = !!(data.analysis_failed || data.summary?.analysis_failed);" in finish
    assert "failed ? '分析未完成'" in finish
    assert "failed ? 'failed'" in finish


# --------------------------------------------------------------------------- UI4-02
def test_ui4_02_video_no_longer_uses_risk_frames_as_review_count():
    assert "$('mCalls').textContent = riskFrames;" not in HTML
    video = _fn("renderVideoResult")
    assert "$('mCalls').textContent = '—';" in video
    # 帧级风险计数仍在正文里；只是不再冒充“需要复核”。
    assert "riskFrames" in video


# --------------------------------------------------------------------------- UI4-03
def test_ui4_03_poll_transient_errors_keep_job_and_retry(tmp_path):
    assert "r892.bench.job = null; syncBenchStart();" not in HTML
    script = _EL_PRELUDE + r"""
let cleared = [];
global.clearInterval = (t) => { cleared.push(t); };
global.setInterval = () => 1;
let apiImpl;
global.api = (...a) => apiImpl(...a);
global.idleRun = 'RUN';
let statusCalls = [];
global.setStatus = (...a) => { statusCalls.push(a); };
global.lockInput = () => {};
let rendered = [];
global.renderVideoResult = (job) => { rendered.push(job); };
global.renderVideoProgress = (job) => { rendered.push(job); };
global.renderStreamJob = () => {};
global.r892SetMsg = (id, html) => { $(id).innerHTML = html; };
global.selectTab = () => {};
global.focusResult = () => {};
let syncCalls = 0;
global.syncBenchStart = () => { syncCalls += 1; };
global.loadCostSummary = () => {};
global.document = { querySelector: () => null };
const r892 = {
  videoJob: 'v1', videoTimer: 11,
  bench: { job: { job_id: 'b1', status: 'running' }, timer: 22, pollErrors: 0 },
  stream: { job: { job_id: 's1' }, timer: 33 },
};
""" + _fn("videoJobFailed") + "\n" + _fn("pollVideoJob") + "\n" + _fn("pollStreamJob") + "\n" + _fn("pollBenchJob") + r"""
(async () => {
  // --- video：瞬断保留 job，不提前解锁，继续轮询重试
  $('runBtn').disabled = true;
  apiImpl = async () => { throw new Error('net blip'); };
  await pollVideoJob();
  assert.equal(r892.videoJob, 'v1');
  assert.equal(r892.videoTimer, 11);
  assert.equal(cleared.length, 0);
  assert.equal($('runBtn').disabled, true);
  assert.match($('videoBox').innerHTML, /正在自动重试/);

  // 404：任务确实不在，才清句柄、恢复输入
  apiImpl = async () => { throw Object.assign(new Error('找不到任务'), { status: 404 }); };
  await pollVideoJob();
  assert.equal(r892.videoJob, null);
  assert.equal(r892.videoTimer, null);
  assert.ok(cleared.includes(11));
  assert.equal($('runBtn').disabled, false);
  assert.match($('videoBox').innerHTML, /视频分析失败/);

  // job.status=error 仍是终态，不能被当成“瞬时错误”永远重试
  r892.videoJob = 'v2'; r892.videoTimer = 12; $('runBtn').disabled = true;
  apiImpl = async () => ({ ok: true, job: { status: 'error', error: 'bad-frame' } });
  await pollVideoJob();
  assert.equal(r892.videoJob, null);
  assert.equal(r892.videoTimer, null);
  assert.match($('videoBox').innerHTML, /bad-frame/);

  // --- stream：瞬断保留 job/timer 与 Stop 能力
  $('streamStartBtn').disabled = true; $('streamStopBtn').disabled = false;
  apiImpl = async () => { throw new Error('net blip'); };
  await pollStreamJob();
  assert.equal(r892.stream.timer, 33);
  assert.equal(r892.stream.job.job_id, 's1');
  assert.equal($('streamStartBtn').disabled, true);
  assert.equal($('streamStopBtn').disabled, false);
  assert.match($('streamMsg').innerHTML, /正在自动重试/);

  // 404：任务没了才清，允许重新开始
  apiImpl = async () => { throw Object.assign(new Error('没找到采集任务'), { status: 404 }); };
  await pollStreamJob();
  assert.equal(r892.stream.timer, null);
  assert.equal(r892.stream.job, null);
  assert.equal($('streamStartBtn').disabled, false);
  assert.equal($('streamStopBtn').disabled, true);

  // --- benchmark：瞬断不置 null、不复用按钮
  apiImpl = async () => { throw new Error('net blip'); };
  await pollBenchJob();
  assert.equal(r892.bench.job.job_id, 'b1');
  assert.equal(r892.bench.timer, 22);
  assert.equal(syncCalls, 0);
  assert.match($('benchMsg').innerHTML, /正在自动重试/);

  apiImpl = async () => { throw Object.assign(new Error('gone'), { status: 404 }); };
  await pollBenchJob();
  assert.equal(r892.bench.job, null);
  assert.equal(r892.bench.timer, null);
  assert.equal(syncCalls, 1);
})().catch((e) => { console.error(e && e.stack || e); process.exit(1); });
"""
    _run_node(tmp_path, script)


# --------------------------------------------------------------------------- UI4-17
def test_ui4_17_open_record_scrolls_to_summary_on_desktop(tmp_path):
    assert 'id="resultHeadline" tabindex="-1"' in HTML
    script = _EL_PRELUDE + r"""
const st = { report: null };
global.state = st;
let opened = 0, scrolled = 0, focused = 0, tabs = [];
global.api = async () => ({ ok: true, report: { sample_id: 's1', report_id: 'r1' } });
global.openReport = () => { opened += 1; $('resultSummary').hidden = false; };
global.selectTab = () => { tabs.push('tab-result'); };
global.focusResult = () => {};
$('resultSummary').hidden = true;
$('resultSummary').scrollIntoView = () => { scrolled += 1; };
$('resultHeadline').focus = () => { focused += 1; };
""" + _fn("openAnalysisRecord") + r"""
(async () => {
  await openAnalysisRecord('r1');
  assert.equal(opened, 1);
  assert.equal(scrolled, 1, '桌面端打开记录后必须滚到结果摘要');
  assert.equal(focused, 1, '应把焦点移到结果标题');
  assert.equal(tabs[0], 'tab-result');
  assert.equal($('recordsMsg').textContent, '');
})().catch((e) => { console.error(e && e.stack || e); process.exit(1); });
"""
    _run_node(tmp_path, script)


# --------------------------------------------------------------------------- UI4-19
def test_ui4_19_raw_guard_marked_as_overridden_by_final_decision():
    think = _fn("renderThinking")
    assert "const guardOverridden = f.auto_decision_allowed === true && fd && fd !== 'auto_candidate';" in think
    assert "不生效：最终判决为" in think
    assert "auto_decision_allowed <b>" in think
    assert "闸门前" in think
