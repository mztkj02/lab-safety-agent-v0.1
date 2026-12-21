"""r896 最后两条 UI P1: FB-09 反馈校准卡片 / PIPE-01 可选 camera_id。"""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")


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
    p = tmp_path / "ui_final_case.cjs"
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
  return __els[id] || (__els[id] = { id, textContent: '', innerHTML: '', hidden: false, disabled: false, className: '', value: '', focus() {} });
}
global.$ = $el;
function fmtPct(v) { return (Number(v) * 100).toFixed(1) + '%'; }
function r892Num(v, d) { return v == null ? '—' : Number(v).toFixed(d == null ? 2 : d); }
"""


# =========================================================================== A. FB-09
def test_fb09_markup_toggle_and_card():
    assert 'id="prefFeedbackTuning"' in HTML
    assert 'id="feedbackTuningCard"' in HTML
    for phrase in ("本地反馈校准（非验收）", "只读预览", "不自动应用", "feedback_tuning_optin"):
        assert phrase in HTML, phrase
    for eid in ("feedbackTuningNotice", "feedbackTuningPreview", "feedbackTuningDraft",
                "feedbackTuningResult", "feedbackTuningMsg"):
        assert f'id="{eid}"' in HTML, eid
    # 独立偏好：读、写、填三处都必须带字段。
    assert "feedback_tuning_optin: $('prefFeedbackTuning').checked" in _fn("r892ReadPrefs")
    assert "feedback_tuning_optin" in _fn("fillPreferences")
    assert "prefFeedbackTuning" in _fn("fillPreferences")
    assert "syncFeedbackTuningState" in _fn("fillPreferences")
    assert "feedbackTuningPreview" in _fn("bindR892") and "feedbackTuningDraft" in _fn("bindR892")
    # 文案明确独立于 accuracy_optin，且不是验收。
    assert "与上面的「本机准确率估算」独立" in HTML
    assert "feedback-tuning/preview" in HTML and "feedback-tuning/draft" in HTML


def test_fb09_sync_disables_without_optin_or_live(tmp_path):
    script = _PRELUDE + _fn("syncFeedbackTuningState") + r"""
syncFeedbackTuningState(false, true);
assert.equal($('feedbackTuningPreview').disabled, true);
assert.equal($('feedbackTuningDraft').disabled, true);
assert.match($('feedbackTuningNotice').textContent, /未开启/);
syncFeedbackTuningState(true, false);
assert.equal($('feedbackTuningPreview').disabled, true, '离线也不可点');
syncFeedbackTuningState(true, true);
assert.equal($('feedbackTuningPreview').disabled, false);
assert.equal($('feedbackTuningDraft').disabled, false);
assert.match($('feedbackTuningNotice').textContent, /已开启/);
assert.match($('feedbackTuningNotice').textContent, /不自动应用|待确认/);
"""
    _run_node(tmp_path, script)


def test_fb09_preview_renders_stats_exemplars_thresholds_warnings_and_provenance(tmp_path):
    script = _PRELUDE + _fn("feedbackTuningProvenance") + _fn("renderFeedbackTuningPreview") + r"""
const data = {
  ok:true, enabled:true, status:'ok', n_feedback:12, preview_only:true, applied:false,
  stats:{n_records:12,n_confirmed:8,n_rejected:3,n_changed:1,n_human_reviewed:0,human_reviewed:0,auto_case:12,
    per_type:{ppe_missing:{n:5,confirmed:3,rejected:2,changed:0,correction_rate:0.4}}},
  exemplars:{positive:[{sample_id:'s-pos',predicted_types:['ppe_missing'],action:'confirm',corrected_types:[],origin:'auto_case',human_reviewed:false}],
    negative:[{sample_id:'s-neg',predicted_types:['food_or_drink'],action:'reject',corrected_types:[],origin:'manual',human_reviewed:true}]},
  threshold_suggestions:[{risk_type:'ppe_missing',n:5,direction:'tighten',advice:'TIGHTEN_ADVICE_XYZ',note:'阈值只能收紧'}],
  warnings:['WARN_XYZ 示例不足']
};
renderFeedbackTuningPreview(data);
const h = $('feedbackTuningResult').innerHTML;
assert.match(h, /只读预览/);
assert.match(h, /不自动应用/);
assert.match(h, /WARN_XYZ/);
assert.match(h, /TIGHTEN_ADVICE_XYZ/);
assert.match(h, /ppe_missing/);
assert.match(h, /s-pos/);
assert.match(h, /自动回路（非人审）/);
assert.match(h, /人工复核/); // manual/human_reviewed=true positive branch can still say it
assert.ok(h.includes('s-neg'));
assert.match(h, /完整 JSON|完整数据/);
"""
    _run_node(tmp_path, script)


def test_fb09_preview_disabled_and_draft_skipped_are_not_shown_applied(tmp_path):
    script = _PRELUDE + _fn("renderFeedbackTuningPreview") + _fn("renderFeedbackTuningDraft") + r"""
renderFeedbackTuningPreview({ok:true,enabled:false,status:'not_enabled',preview_only:true,applied:false,warnings:[]});
let h = $('feedbackTuningResult').innerHTML;
assert.match(h, /未启用|未开启/);
assert.doesNotMatch(h, /已应用/);

renderFeedbackTuningDraft({ok:true,enabled:true,applied:false,pending_confirmation:true,preview_only:false,
  proposals:[{risk_type:'ppe_missing',change:'PROPOSAL_XYZ',reason:'R'}], rationale:'RATIONALE_XYZ', ai:{skipped:false},
  warnings:[], stats:{}, exemplars:{positive:[],negative:[]}, threshold_suggestions:[]});
h = $('feedbackTuningResult').innerHTML;
assert.match(h, /pending_confirmation=true/);
assert.match(h, /applied=false/);
assert.match(h, /待确认/);
assert.match(h, /PROPOSAL_XYZ/);
assert.match(h, /RATIONALE_XYZ/);
assert.doesNotMatch(h, /已应用成功/);

renderFeedbackTuningDraft({ok:true,enabled:true,applied:false,pending_confirmation:true,
  proposals:[], rationale:'', ai:{skipped:true,reason:'SKIP_REASON_XYZ',rationale:'SKIP_RATIONALE_XYZ',validation_errors:['JSON_BAD_XYZ']},
  warnings:[], stats:{}, exemplars:{positive:[],negative:[]}, threshold_suggestions:[]});
h = $('feedbackTuningResult').innerHTML;
assert.match(h, /SKIP_REASON_XYZ/);
assert.match(h, /SKIP_RATIONALE_XYZ/);
assert.match(h, /JSON_BAD_XYZ/);
assert.match(h, /applied=false/);
assert.match(h, /待确认/);
assert.doesNotMatch(h, /已应用成功/);
"""
    _run_node(tmp_path, script)


def test_fb09_endpoints_and_no_auto_apply_paths():
    prev = _fn("loadFeedbackTuningPreview")
    draft = _fn("requestFeedbackTuningDraft")
    assert "/api/feedback-tuning/preview" in prev and "api(" in prev
    assert "renderFeedbackTuningPreview" in prev
    assert "/api/feedback-tuning/draft" in draft
    # r896 final-integrations PF-06：可带 orchestrator profile_id；未选时不发 profile_id。
    assert "r892Json('/api/feedback-tuning/draft', 'POST', pid ? { profile_id: pid } : {})" in draft
    assert "renderFeedbackTuningDraft" in draft
    # 不得出现自动应用请求（promote / rollback / 写回 prompt/threshold）。
    for bad in ("/api/rollback", "promote", "apply_feedback_tuning", "autoApply"):
        assert bad not in prev and bad not in draft, bad
    assert "pending_confirmation" in _fn("renderFeedbackTuningDraft")
    assert "applied" in _fn("renderFeedbackTuningDraft")


# =========================================================================== B. camera_id
def test_camera_controls_markup_and_submit_only_when_nonempty():
    assert 'id="cameraId"' in HTML
    for eid in ("genCameraId", "clearCameraId", "cameraIdSummary"):
        assert f'id="{eid}"' in HTML, eid
    assert "仅同一监测会话的连续独立帧" in HTML
    assert "换会话" in HTML and "重置" in HTML
    assert "每次上传独立" in HTML
    assert "appendCameraId(fd)" in _fn("runAnalysis")
    assert "appendCameraId(fd)" in _fn("runVideoAnalysis")
    fn = _fn("appendCameraId")
    assert "if (id)" in fn or "if (cameraId)" in fn, "默认空值不得提交 camera_id"
    assert "fd.append('camera_id'" in fn


def test_camera_id_normalization_generate_persist_and_restore(tmp_path):
    script = _PRELUDE + r"""
let store = {};
global.localStorage = {getItem:(k)=>(k in store ? store[k] : null), setItem:(k,v)=>{store[k]=String(v);}, removeItem:(k)=>{delete store[k];}};
const CAMERA_ID_KEY = 'labscope.cameraId';
""" + _fn("normalizeCameraId") + _fn("readCameraId") + _fn("saveCameraId") + _fn("generateCameraId") + _fn("initCameraId") + _fn("appendCameraId") + r"""
assert.equal(normalizeCameraId('  lab-cam-01  '), 'lab-cam-01');
assert.equal(normalizeCameraId('a\nb\tc'), 'abc');
assert.equal(normalizeCameraId('x'.repeat(140)).length, 120);
// 默认空：不写 camera_id → r895 服务器仍为每次上传独立 scope。
$('cameraId').value = '';
let fd = new FormData(); appendCameraId(fd);
assert.equal(fd.has('camera_id'), false);
// 有值才带字段，值 trim 后发送。
$('cameraId').value = '  lab-cam-01 ';
fd = new FormData(); appendCameraId(fd);
assert.equal(fd.get('camera_id'), 'lab-cam-01');
// 存 localStorage；刷新后 init 恢复可复用。
saveCameraId('lab-cam-01');
assert.equal(store['labscope.cameraId'], 'lab-cam-01');
$('cameraId').value = '';
initCameraId();
assert.equal($('cameraId').value, 'lab-cam-01');
assert.match($('cameraIdSummary').textContent, /当前监测会话/);
// 一键生成：有 monitor- 前缀 + 写 localStorage。
const gen = generateCameraId();
assert.match(gen, /^monitor-/);
assert.equal(store['labscope.cameraId'], gen);
assert.equal($('cameraId').value, gen);
// 清除：值空、storage 删除、之后不带字段。
saveCameraId('');
assert.equal(store['labscope.cameraId'], undefined);
assert.equal(readCameraId(), '');
fd = new FormData(); appendCameraId(fd);
assert.equal(fd.has('camera_id'), false);
assert.match($('cameraIdSummary').textContent, /每次上传独立/);
"""
    _run_node(tmp_path, script)


def test_camera_binds_and_boot_init():
    b = _fn("bindEvents")
    for eid in ("genCameraId", "clearCameraId", "cameraId"):
        assert eid in b, eid
    assert "initCameraId()" in _fn("boot")
    assert "CAMERA_ID_KEY" in HTML
    # 默认 HTML 输入无 value（空）。
    tag = re.search(r'<input[^>]*id="cameraId"[^>]*>', HTML).group(0)
    assert " value=" not in tag
    # 说明默认独立 scope 与同会话条件。
    for phrase in ("留空", "每次上传独立", "≥阈值", "换会话"):
        assert phrase in HTML, phrase
