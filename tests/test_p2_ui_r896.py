"""r896 P2 清零 — audit-ui-1 的 56 条中已修项的 UI 静态/Node 回归。

默认读当前 ui/index.html；设 UI_P2_UNDER_TEST 可对旧快照跑同一份断言（红基线）。
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import json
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
    p = tmp_path / "p2_ui_case.cjs"
    p.write_text("'use strict';\n" + script, encoding="utf-8")
    out = subprocess.run([node, str(p)], capture_output=True, text=True, encoding="utf-8", timeout=40)
    assert out.returncode == 0, (out.stdout or "") + (out.stderr or "")


_PRELUDE = r"""
const assert = require('node:assert/strict');
const __els = {};
function __esc(s) {
  return String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}
const esc = __esc;
function $el(id) {
  return __els[id] || (__els[id] = { id, textContent: '', innerHTML: '', hidden: false, disabled: false, className: '', value: '', title: '', classList: { add(){}, remove(){}, toggle(){} }, focus(){}, querySelector(){return null;} });
}
global.$ = $el;
function r892SetMsg(id, html) { $el(id).innerHTML = html; }
"""


# ---------------------------------------------------------------- UI1-03/04/05/06/09/10/11/12/17
def test_p2_ui_upload_hint_and_accessible_feedback_form(tmp_path):
    assert 'id="uploadRouteHint"' in HTML and "uploadRouteHintText" in _fn("renderEnv")
    script = _PRELUDE + _fn("r892Host") + _fn("uploadRouteHintText") + r"""
assert.match(uploadRouteHintText(null, false), /不会上传|不会调用/);
assert.match(uploadRouteHintText({mode:'mock'}, true), /不会把素材发给云端/);
const h = uploadRouteHintText({mode:'api', base_url:'https://open.bigmodel.cn/api/paas/v4', model:'glm-4v-flash'}, true);
assert.match(h, /open\.bigmodel\.cn/); assert.match(h, /glm-4v-flash/);
assert.match(h, /同意发送/);
"""
    _run_node(tmp_path, script)
    # labels 通过 for= 绑定（11 个控件的代表）
    for fid in ("invName", "invHazard", "invState", "invStorage", "invAliases", "invBy", "invNote",
                "fbOriginal", "fbCorrect", "fbSeverity", "fbNote"):
        assert f'for="{fid}"' in HTML, fid
    assert 'maxlength="500"' in HTML and 'id="fbReviewer"' in HTML
    assert 'id="fbNoteCount"' in HTML and 'id="fbReviewer"' in HTML
    assert "prompt('请填写纠错/复核人" not in _fn("submitFeedback")
    assert 'id="invMsg" role="status" aria-live="polite"' in HTML
    assert '<div id="fbResult" role="status" aria-live="polite">' in HTML
    for color in ("#5f7185", "#55697a", "#68788a"):
        assert color in HTML
    assert "color:#7a899b" not in HTML and "color:#6b7e90" not in HTML and "color:#8593a5" not in HTML
    assert 'role="presentation"' in HTML and HTML.count('role="presentation"') >= 4
    assert 'class="skip-link" href="#mainContent"' in HTML and '<main id="mainContent" tabindex="-1">' in HTML
    assert '$(\'fbCorrect\').addEventListener(\'change\', syncFeedbackSeverity)' in HTML
    assert "correct_severity: $('fbCorrect').value === 'normal' ? 'low' : $('fbSeverity').value" in HTML


def test_p2_ui_feedback_severity_sync_and_note_count(tmp_path):
    script = _PRELUDE + _fn("syncFeedbackSeverity") + _fn("updateFbNoteCount") + r"""
$('fbCorrect').value = 'normal'; $('fbSeverity').value = 'high';
syncFeedbackSeverity();
assert.equal($('fbSeverity').disabled, true); assert.equal($('fbSeverity').value, 'low');
$('fbCorrect').value = 'ppe_missing'; syncFeedbackSeverity();
assert.equal($('fbSeverity').disabled, false);
$('fbNote').value = 'abcde'; updateFbNoteCount(); assert.equal($('fbNoteCount').textContent, '5 / 500');
"""
    _run_node(tmp_path, script)


# ---------------------------------------------------------------- UI1-07/13/15/16
def test_p2_ui_event_filter_sync_and_open_detail_busy():
    assert "const queueOnly = $('eventQueueOnly').checked && !$('eventStatus').value;" in HTML
    assert "if ($('eventStatus').value) $('eventQueueOnly').checked = false;" in HTML
    assert "if ($('eventQueueOnly').checked) $('eventStatus').value = '';" in HTML
    duty = _fn("bindEvents")[_fn("bindEvents").index("$('dutyReviewBtn')"):]
    assert "$('eventStatus').value = '';" in duty and "$('eventSearch').value = '';" in duty
    assert "if (request !== eventDetailRequest) return;" in _fn("openEvent")
    assert "data-event-retry" in HTML
    assert "if (state.reviewBusy) return;" in _fn("submitEventReview")
    assert "state.reviewBusy = event.event_id;" in _fn("submitEventReview")
    assert "state.reviewBusy = ''; button.disabled = false;" in _fn("submitEventReview")


def test_p2_ui_stream_url_credentials_are_moved_out_of_url(tmp_path):
    assert "不要把 user:pass 写进 URL" in HTML
    assert "migrateStreamUrlCredentials" in _fn("streamPayload")
    script = _PRELUDE + _fn("splitStreamUrlCredentials") + _fn("migrateStreamUrlCredentials") + _fn("streamPayload") + r"""
let c = splitStreamUrlCredentials('rtsp://admin:p%40ss@192.168.1.64:554/Streaming/Channels/101');
assert.equal(c.user, 'admin'); assert.equal(c.password, 'p@ss');
assert.equal(c.url, 'rtsp://192.168.1.64:554/Streaming/Channels/101');
c = splitStreamUrlCredentials('http://example.test/live.m3u8'); assert.equal(c.user, ''); assert.equal(c.url, 'http://example.test/live.m3u8');
// migrate on blur & payload: URL 不再带密码，生成带凭据 URL 只用于请求
$('streamUrl').value = 'rtsp://admin:secret@192.168.1.64:554/Streaming/Channels/101';
$('streamUser').value = ''; $('streamPass').value = '';
migrateStreamUrlCredentials();
assert.equal($('streamUrl').value, 'rtsp://192.168.1.64:554/Streaming/Channels/101');
assert.equal($('streamUser').value, 'admin'); assert.equal($('streamPass').value, 'secret');
const p = streamPayload();
assert.match(p.url, /rtsp:\/\/admin:secret@192\.168\.1\.64:554\/Streaming\/Channels\/101/);
"""
    _run_node(tmp_path, script)


# ---------------------------------------------------------------- UI1-08 / UI1-14 / UI1-15 / UI3-11
def test_p2_ui_already_fixed_and_start_guide_text():
    assert ".topbar .page-name{display:none}" in HTML  # UI1-08 (前序 UX-01)
    assert "当前 .env 模型" not in HTML and "当前 GLM-4V-Flash" not in HTML
    assert "不代表当前配置" in HTML  # UI1-14: 静态准确率不再称“当前”
    # r896 final-integrations：PF-06 已让 orchestrator 用于 feedback prompt 草案；旧“无消费端”文案必须消失。
    assert "暂无消费端" not in HTML and "反馈→prompt 提案未接" not in HTML
    assert "生成反馈校准的 prompt 草案" in HTML and "applied=False" in HTML
    assert "const collapsed = configured && uxStartCollapsed();" in _fn("renderStartGuide")
    assert "box.classList.toggle('collapsed', collapsed);" in _fn("renderStartGuide")


# ---------------------------------------------------------------- UI2 settings & fusion
def test_p2_ui_settings_dirty_busy_fusion_warning_and_no_draft_reset():
    assert "let settingsBusy = false;" in HTML
    assert "if (state.settingsDirty) return false;" in _fn("loadSettings")
    assert "state.settingsDirty = false;" in _fn("renderSettings")
    assert "if (settingsBusy) return;" in _fn("saveSettings")
    assert "data.fusion_user_model.action === 'error'" in _fn("saveSettings")
    assert "写入融合来源失败" in _fn("saveSettings")
    assert "state.fusionDraft = {};" not in _fn("loadModelRef")
    for name in ("fusionToggle", "fusionSaveWeight"):
        fn = _fn(name)
        assert "audit_error" in fn
        assert "data.changed" in fn and "data.note" in fn
        assert "loadGatewayStatus(false)" in fn
    assert "@" not in "x" and "await loadGatewayStatus(false);" in _fn("fusionRollback")
    assert "const shownW = data.source && data.source.weight != null ? data.source.weight : w;" in _fn("fusionSaveWeight")
    assert "data-prof-action=\"clear-key\"" in HTML
    assert "async function clearProfileKey(" in HTML and "clear_key: true" in _fn("clearProfileKey")
    assert "clear-key" in _fn("onProfilesClick")


def test_p2_ui_usd_and_fusion_weight_format(tmp_path):
    script = _PRELUDE + _fn("r892Usd") + _fn("fusionWeightText") + r"""
assert.equal(r892Usd(0), '$0');
assert.equal(r892Usd(0.00003), '<$0.01');
assert.equal(r892Usd(0.0123), '$0.0123');
assert.equal(fusionWeightText(0.3), '0.30');
assert.equal(fusionWeightText(0.333), '0.333');
assert.equal(fusionWeightText(0.123456), '0.1235');
"""
    _run_node(tmp_path, script)


# ---------------------------------------------------------------- UI2-05, UI2-06, UI2-07, UI2-10/11
def test_p2_ui_ai_overview_error_and_seq():
    overview = _fn("loadAiOverview")
    assert "const seq = ++state.aiOverviewSeq;" in overview
    assert "if (seq !== state.aiOverviewSeq) return null;" in overview
    assert "state.aiOverview = null;" in overview
    assert "state.aiError = err.message;" in overview
    assert "视觉模型状态读取失败" in _fn("renderAiGuide")


# ---------------------------------------------------------------- UI3-06/07/12/14/15/18/19
def test_p2_ui_inventory_clear_and_reset():
    inv = _fn("loadInventory")
    assert "$('invWarnings').innerHTML = '';" in inv
    assert "id=\"invRetry\"" in inv or "invRetry" in inv
    sub = _fn("submitInventory")
    for field in ("invAliases", "invStorage", "invBy"):
        assert f"$('{field}').value = ''" in sub
    assert "$('invHazard').value = 'flammable'" in sub and "$('invState').value = 'liquid'" in sub


def test_p2_ui_prompt_dirty_and_bbox_tokens():
    assert "state.ptDirty" in _fn("openPromptEditor") and "state.ptDirty" in _fn("closePromptEditor")
    assert "确定丢弃" in _fn("closePromptEditor")
    assert "closePromptEditor(true)" in _fn("submitPromptEditor")
    assert "dlg.addEventListener('cancel'" in HTML
    assert "data-close" in HTML
    assert "bboxLoadedKey" in HTML
    assert "screen.bboxCorrection" not in HTML
    assert "status=pending" in _fn("loadBboxSource")
    assert "renderBboxCorrection(errorText = '')" in HTML
    assert "批准失败" in _fn("approveBboxCorrection")
    assert "<dt>帧</dt>" in HTML and "<dt>样本</dt>" in HTML
    assert "if (token !== state.bboxLoadToken) return;" in _fn("submitBboxCorrection")
    assert "if (token !== state.bboxLoadToken || !state.bboxCorrection" in _fn("approveBboxCorrection")


def test_p2_ui_analyze_cancel_and_signals():
    run = _fn("runAnalysis")
    assert 'id="runCancel"' in HTML and "$('runCancel').addEventListener('click'" in HTML
    assert "new AbortController()" in run and "opts.signal = controller.signal" in run
    assert "600000" in run and "state.analyzeTimedOut = true" in run
    assert "err.name === 'AbortError'" in _fn("api") and "已取消等待" in run
    assert "state.analyzeAbort = null;" in run and "$('runCancel').hidden = true;" in run


# ---------------------------------------------------------------- UI3-05 / UI3-08 / 413 / UI4-04
def test_p2_ui_twin_seq_review_busy_413_and_poll_guards():
    tw = _fn("runTwin")
    assert "state.twinSeq = seq;" in tw and "state.twinBusy = true;" in tw
    assert "seq !== state.twinSeq" in tw and "state.report.report_id || state.report.sample_id || ''" in tw
    assert "if (state.reviewBusy) return;" in _fn("submitEventReview")
    assert "if (state.reviewBusy || !state.live) return;" in _fn("quickReview")
    # 413 error must carry status before throw
    api = _fn("api")
    assert "err.status = res.status;" in api
    assert "if (res.status === 413)" in api
    assert "const err = new Error('上传内容超过 64 MB 上限" in api and "err.status = 413;" in api
    # in-flight + generation guards in all three pollers
    for fn_name in ("pollBenchJob", "pollVideoJob", "pollStreamJob"):
        fn = _fn(fn_name)
        assert ("pollBusy" in fn) or ("PollBusy" in fn), fn_name
    assert "r892.bench.job !== j" in _fn("pollBenchJob")
    assert "r892.videoJob !== jid" in _fn("pollVideoJob")
    assert "r892.stream.job.job_id !== j.job_id" in _fn("pollStreamJob")


# ---------------------------------------------------------------- UI4-05/06/12/13/14/15/16/20/21/22/23
def test_p2_ui_profile_save_preserves_disabled_and_protocol_auto():
    sp = _fn("saveProfile")
    assert "existing.enabled === false ? false : anyTask" in sp
    assert "existing = editing ? r892ProfileById(editing) : null;" in sp
    assert "inferProfileProtocol" in sp and "profileNameError" in sp
    assert "if (warns) $('profilesMsg').insertAdjacentHTML('beforeend'" in sp
    assert "profileNameError" in _fn("applyProfilePreset")
    assert "profileNameError" in _fn("saveProfile")
    assert "if (!$('profileName').value.trim()) $('profileName').value = preset.label || preset.model || ''" in _fn("applyProfilePreset")
    assert "data-prof-action=\"clear-key\"" in HTML

def test_p2_ui_versions_download_cost_bench_and_report_warnings():
    rv = _fn("refreshVersions")
    assert "if (!res.ok) throw new Error(`HTTP ${res.status}`);" in rv
    assert "state.versionsError" in rv and "data-versions-retry" in HTML
    dl = _fn("download")
    assert "mdFallbackReason" in dl and "前端简化版" in dl
    assert "downloadMsg" in HTML and "downloadMsg" in dl
    assert "花费汇总读取失败" in _fn("loadCostSummary")
    assert "r892.costError" in _fn("loadCostSummary")
    assert "loadError" in _fn("loadBenchDatasets") and "planError" in _fn("updateBenchPlan")
    assert "r892.bench.loaded" in _fn("syncBenchStart")
    assert "benchProgress').innerHTML = `<div class=\"r892-infobox\"><b>评测已完成" in HTML
    assert "$('waiting').hidden = true;" in _fn("videoJobFailed")
    assert "正在停止（等当前帧）" in HTML
    assert "if (tab.dataset.panel === 'settings')" in _fn("selectTab")
    assert "if (tab.dataset.panel === 'benchmark') initBenchmark();" in _fn("selectTab")
    assert "if (tab.dataset.panel === 'stream') initStreamPage();" in _fn("selectTab")
    assert "if (tab.dataset.panel === 'records') loadAnalysisRecords();" in _fn("selectTab")
    assert "$('dlPdf').disabled = true;" in _fn("finishReport")
    assert "共 ${total} 条事件，已显示 ${loaded} 条" in _fn("updateEventSummary")
    assert "共 ${total} 条分析记录，已显示 ${loaded} 条" in _fn("updateRecordsMsg")
    assert "若本次其实是高危实验" in HTML and "analysis_failed" in _fn("renderResultSummary")
    assert "data.event_error" in _fn("renderReport") and "data.markdown_warning" in _fn("renderReport")
    assert "['rejected', 'resolved', 'simulated', 'analysis_failed'].includes(f.status)" in HTML
    assert "旧 GT 439（已作废，仅回归）" in HTML and "已作废，仅回归" in _fn("loadBenchDatasets")


def test_p2_ui_w3_br12_high_filter_and_mock_model_literal():
    rr = _fn("renderResultSummary")
    assert "['rejected', 'resolved', 'simulated', 'analysis_failed'].includes(f.status)" in rr
    assert "f.risk_type !== 'analysis_failed'" in rr
    # 已有的 mock 同样只是标注，不是当作真实调用
    assert "模拟调用 ${esc(data.model_calls ?? '—')} 次（未真实调用）" in rr


def test_p2_status_json_covers_all_56_triage_items_once():
    tri = (ROOT / "reports" / "fusion" / "qa" / "P2_TRIAGE_r896.md").read_text(encoding="utf-8")
    sec = tri.split("## audit-ui-1", 1)[1].split("\n## ", 1)[0]
    ids = re.findall(r"^- `([^`]+)`", sec, re.M)
    data = json.loads((ROOT / "reports" / "fusion" / "qa" / "p2_status_audit-ui-1.json").read_text(encoding="utf-8"))
    assert len(ids) == 56
    by_id = {r["id"]: r for r in data}
    assert [i for i in by_id if i in set(ids)] == ids
    assert len({r["id"] for r in data}) == len(data)
    assert all(r.get("status") in {"fixed", "already_fixed", "wontfix", "handoff"} for r in data)
    assert all((r.get("reason") or "").strip() and (r.get("test") or "").strip() for r in data)
