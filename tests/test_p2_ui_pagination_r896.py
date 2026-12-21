"""r896 p2-handoff-pagination-ui: UI3-16 events + UI4-07 analysis_records 的 total/加载更多回归。

默认读当前 ui/index.html；设 UI_P2_UNDER_TEST 可对旧 HEAD 快照跑同一断言（红基线）。
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
UI_PATH = Path(os.environ.get("UI_P2_UNDER_TEST") or (ROOT / "ui" / "index.html"))
HTML = UI_PATH.read_text(encoding="utf-8")


def _fn(name: str) -> str:
    pat = re.compile(r"(?m)^(?:async\s+)?function\s+" + re.escape(name) + r"\s*\(")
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
        pytest.skip("node 不可用")
    p = tmp_path / "p2_ui_pagination_case.cjs"
    p.write_text("'use strict';\n" + script, encoding="utf-8")
    out = subprocess.run([node, str(p)], capture_output=True, text=True, encoding="utf-8", timeout=40)
    assert out.returncode == 0, (out.stdout or "") + (out.stderr or "")


_PRELUDE = r"""
const assert = require('node:assert/strict');
const __els = {};
function __el(id) {
  return __els[id] || (__els[id] = { id, textContent: '', innerHTML: '', hidden: false, disabled: false, className: '', value: '', checked: false, title: '', classList: { add(){}, remove(){}, toggle(){} }, focus(){}, addEventListener(){}, querySelector(){ return null; }, querySelectorAll(){ return []; } });
}
function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }
global.$ = __el;
global.document = { querySelectorAll(){ return []; } };
global.RISK_LABELS = {}; global.SEV_LABELS = {};
global.statusBadge = () => ''; global.eventNeedsReview = () => true;
global.eventReason = () => ''; global.eventEvidence = () => ''; global.eventSuggestion = () => '';
global.loadDutyAlertCount = () => {}; global.renderDutyOverview = () => {}; global.setPill = () => {};
"""


def test_p2_ui_event_pagination_total_dedupe_retry_and_all_loaded(tmp_path):
    script = _PRELUDE + r"""
let eventListRequest = 0;
const state = {
  live: true, events: [], selectedEvent: null, queueCount: null, eventsError: '', eventsLoaded: false,
  eventsTotal: null, eventsHasMore: false, eventsNextOffset: null, eventsNextCursor: '',
  eventsLoadingMore: false, eventsLoadMoreError: '', eventsEndpoint: '', eventsQuery: '',
};
""" + _fn("updateEventSummary") + _fn("eventLoadMoreHtml") + _fn("renderEvents") + _fn("loadEvents") + _fn("loadMoreEvents") + r"""
const calls = [];
let cursor2Attempts = 0;
global.api = async (url) => {
  calls.push(url);
  if (url.includes('cursor=2')) {
    cursor2Attempts += 1;
    if (cursor2Attempts === 1) throw new Error('boom');
    return { ok: true, events: [{event_id:'e2'}, {event_id:'e3'}], total: 5, has_more: true, next_offset: 3, next_cursor: '3', queue_count: 3 };
  }
  if (url.includes('cursor=3')) {
    return { ok: true, events: [{event_id:'e4'}, {event_id:'e5'}], total: 5, has_more: false, next_offset: null, next_cursor: null, queue_count: 3 };
  }
  if (url === '/api/events?limit=200') {
    return { ok: true, events: [{event_id:'e1'}, {event_id:'e2'}], total: 5, count: 2, has_more: true, next_offset: 2, next_cursor: '2', queue_count: 3 };
  }
  if (url === '/api/events?limit=200&legacy=1') {
    return { ok: true, events: [{event_id:'old1'}, {event_id:'old2'}], count: 2 };
  }
  throw new Error('unexpected url ' + url);
};
(async () => {
  await loadEvents();
  assert.equal(state.events.length, 2);
  assert.equal(state.eventsTotal, 5);
  assert.equal(state.eventsHasMore, true);
  assert.match($('eventSummary').textContent, /共 5 条事件，已显示 2 条/);
  assert.match($('eventList').innerHTML, /eventsLoadMoreBtn/);
  assert.ok(calls[0].includes('limit=200'));

  await loadMoreEvents(); // first attempt fails → button is retry
  assert.equal(state.eventsLoadingMore, false);
  assert.equal(state.eventsLoadMoreError, 'boom');
  assert.match($('eventList').innerHTML, /加载更多事件失败：boom/);
  assert.match($('eventList').innerHTML, /重试加载更多/);

  await loadMoreEvents(); // retry uses the same cursor; e2 must be de-duplicated
  assert.equal(state.events.length, 3, 'duplicate event_id must not be appended');
  assert.deepEqual(state.events.map(e => e.event_id), ['e1','e2','e3']);
  assert.equal(state.eventsTotal, 5);
  assert.equal(state.eventsHasMore, true);
  assert.ok(calls[2].includes('cursor=2'));
  assert.ok(calls[2].includes('limit=200'));

  await loadMoreEvents(); // final page
  assert.deepEqual(state.events.map(e => e.event_id), ['e1','e2','e3','e4','e5']);
  assert.equal(state.eventsHasMore, false);
  assert.match($('eventSummary').textContent, /已全部加载/);
  assert.doesNotMatch($('eventList').innerHTML, /eventsLoadMoreBtn/);

})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
"""
    _run_node(tmp_path, script)


def test_p2_ui_records_pagination_total_dedupe_retry_and_all_loaded(tmp_path):
    script = _PRELUDE + r"""
const r892 = {
  records: [], recordsLoaded: false, recordsTotal: null, recordsHasMore: false,
  recordsNextOffset: null, recordsNextCursor: '', recordsLoadingMore: false, recordsLoadMoreError: '', recordsSeq: 0,
};
global.state = { live: true };
""" + _fn("updateRecordsMsg") + _fn("recordsLoadMoreHtml") + _fn("renderRecords") + _fn("loadAnalysisRecords") + _fn("loadMoreRecords") + r"""
const calls = [];
let cursor2Attempts = 0;
global.api = async (url) => {
  calls.push(url);
  if (url.includes('cursor=2')) {
    cursor2Attempts += 1;
    if (cursor2Attempts === 1) throw new Error('boom');
    return { ok: true, records: [{id:'r2'},{id:'r3'}], total: 5, has_more: true, next_offset: 3, next_cursor: '3' };
  }
  if (url.includes('cursor=3')) {
    return { ok: true, records: [{id:'r4'},{id:'r5'}], total: 5, has_more: false, next_offset: null, next_cursor: null };
  }
  if (url === '/api/analysis_records?limit=50') {
    return { ok: true, records: [{id:'r1'},{id:'r2'}], count: 2, total: 5, offset: 0, has_more: true, next_offset: 2, next_cursor: '2' };
  }
  throw new Error('unexpected url ' + url);
};
(async () => {
  await loadAnalysisRecords();
  assert.equal(r892.records.length, 2);
  assert.equal(r892.recordsTotal, 5);
  assert.equal(r892.recordsHasMore, true);
  assert.match($('recordsMsg').textContent, /共 5 条分析记录，已显示 2 条/);
  assert.match($('recordsList').innerHTML, /recordsLoadMoreBtn/);

  await loadMoreRecords(); // fail → retry button, no duplicate
  assert.equal(r892.recordsLoadingMore, false);
  assert.equal(r892.recordsLoadMoreError, 'boom');
  assert.match($('recordsList').innerHTML, /加载更多记录失败：boom/);
  assert.match($('recordsList').innerHTML, /重试加载更多/);

  await loadMoreRecords(); // retry success, duplicate r2 removed
  assert.deepEqual(r892.records.map(r => r.id), ['r1','r2','r3']);
  assert.equal(r892.recordsTotal, 5);
  assert.equal(r892.recordsHasMore, true);
  assert.ok(calls[2].includes('cursor=2'));

  await loadMoreRecords(); // final page
  assert.deepEqual(r892.records.map(r => r.id), ['r1','r2','r3','r4','r5']);
  assert.equal(r892.recordsHasMore, false);
  assert.match($('recordsMsg').textContent, /已全部加载/);
  assert.doesNotMatch($('recordsList').innerHTML, /recordsLoadMoreBtn/);
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
"""
    _run_node(tmp_path, script)


def test_p2_ui_pagination_legacy_response_compat(tmp_path):
    """旧服务没有 total/has_more/next_*：不报错、不显示加载更多、不使用数组长度冒充 total。"""
    script = _PRELUDE + r"""
let eventListRequest = 0;
const state = {
  live: true, events: [], selectedEvent: null, queueCount: null, eventsError: '', eventsLoaded: false,
  eventsTotal: null, eventsHasMore: false, eventsNextOffset: null, eventsNextCursor: '',
  eventsLoadingMore: false, eventsLoadMoreError: '', eventsEndpoint: '', eventsQuery: '',
};
global.api = async (url) => ({ ok: true, events: [{event_id:'old1'}, {event_id:'old2'}], count: 2 });
global.loadMoreEvents = async () => {};
""" + _fn("updateEventSummary") + _fn("eventLoadMoreHtml") + _fn("renderEvents") + _fn("loadEvents") + r"""
(async () => {
  await loadEvents();
  assert.equal(state.events.length, 2);
  assert.equal(state.eventsTotal, null);
  assert.equal(state.eventsHasMore, false);
  assert.equal(state.eventsError, '');
  assert.match($('eventSummary').textContent, /^显示 2 条事件/);
  assert.doesNotMatch($('eventSummary').textContent, /共 /);
  assert.doesNotMatch($('eventList').innerHTML, /eventsLoadMoreBtn/);
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
"""
    _run_node(tmp_path, script)


def test_p2_ui_pagination_is_wired_into_page():
    # The UI must show real total, use the pagination button/functions, and not claim "max 200" only.
    assert "function updateEventSummary()" in HTML
    assert "function eventLoadMoreHtml()" in HTML
    assert "function loadMoreEvents()" in HTML
    assert "function updateRecordsMsg()" in HTML
    assert "function recordsLoadMoreHtml()" in HTML
    assert "function loadMoreRecords()" in HTML
    assert "params.set('limit', '200');" in _fn("loadEvents")
    assert "eventsLoadMoreBtn" in HTML and "recordsLoadMoreBtn" in HTML
    assert "还有更多，可点“加载更多”" in HTML
    assert "当前最多显示前 200 条" not in HTML
    assert "当前接口只返回最近 50 条" not in HTML
