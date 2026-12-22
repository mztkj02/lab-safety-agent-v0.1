"""r896 UI final integrations: PT-04 template selector + PF-06 orchestrator copy/profile + clear saved key.

Covers only ui/index.html behavior exposed by the already-landed server endpoints:
- POST /api/analyze optional multipart template_id (no prompt_template_path)
- POST /api/feedback-tuning/draft optional profile_id (orchestrator profile)
- POST /api/settings/clear_api_key and has_saved_key
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UI_PATH = Path(os.environ.get("UI_FINAL_UNDER_TEST") or (ROOT / "ui" / "index.html"))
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
        import pytest
        pytest.skip("node 不可用")
    p = tmp_path / "ui_final_integrations_case.cjs"
    p.write_text("'use strict';\n" + script, encoding="utf-8")
    out = subprocess.run([node, str(p)], capture_output=True, text=True, encoding="utf-8", timeout=40)
    assert out.returncode == 0, (out.stdout or "") + (out.stderr or "")


_PRELUDE = r"""
const assert = require('node:assert/strict');
const __els = {};
function __el(id) {
  return __els[id] || (__els[id] = { id, textContent: '', innerHTML: '', hidden: false, disabled: false, className: '', value: '', checked: false, title: '', classList: { add(){}, remove(){}, toggle(){} }, focus(){}, addEventListener(){} });
}
function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }
global.$ = __el;
"""


def test_pt04_template_selector_risk_only_default_and_multipart():
    assert 'id="analysisTemplate"' in HTML
    assert 'value="">策略默认（不传 template_id）' in HTML
    assert "task=risk" in _fn("updateAnalysisTemplateHint")
    assert "t.task === 'risk'" in _fn("renderAnalysisTemplateOptions")
    assert "if (templateId) fd.append('template_id', templateId);" in _fn("runAnalysis")
    assert "const templateId = $('analysisTemplate') ? $('analysisTemplate').value : '';" in _fn("runAnalysis")
    assert "prompt_template_path" not in HTML, "UI 不能发送/提及模板服务器路径字段"
    assert "renderAnalysisTemplateOptions();" in _fn("loadPromptTemplates")
    assert "loadPromptTemplates();" in _fn("boot")
    assert "$('analysisTemplate').addEventListener('change', updateAnalysisTemplateHint);" in HTML
    # 400 template error must be visible without opening expert details.
    run = _fn("runAnalysis")
    assert "err.status === 400 && /提示词模板/.test" in run
    assert "请改选有效模板或切回“策略默认”后重试" in run
    # pipeline_wired true copy/language in the two entry points.
    assert "选了 risk 模板后" in HTML or "选中 risk 模板后" in HTML
    assert "bbox 容器框模板已排除" in HTML
    assert "不会自动改分析提示词" in HTML
    assert "模板库仅用于参考与自定义保存" not in HTML


def test_pt04_template_options_node_filter_preserve_and_bbox_exclusion(tmp_path):
    script = _PRELUDE + r"""
const state = { ptTemplates: [
  { id: 'risk_builtin', name: '风险盲评内置', task: 'risk', builtin: true },
  { id: 'user_risk', name: '我的风险模板', task: 'risk', builtin: false },
  { id: 'bbox_builtin', name: '容器框内置', task: 'bbox', builtin: true },
], ptError: '' };
""" + _fn("updateAnalysisTemplateHint") + _fn("renderAnalysisTemplateOptions") + r"""
renderAnalysisTemplateOptions();
let html = $('analysisTemplate').innerHTML;
assert.match(html, /策略默认/);
assert.match(html, /risk_builtin/); assert.match(html, /user_risk/);
assert.doesNotMatch(html, /bbox_builtin/);
assert.equal($('analysisTemplate').value, '');
assert.match($('analysisTemplateHint').textContent, /bbox 容器框模板已排除/);

$('analysisTemplate').value = 'user_risk'; updateAnalysisTemplateHint();
assert.match($('analysisTemplateHint').textContent, /我的风险模板/);
assert.match($('analysisTemplateHint').textContent, /perception\/baseline/);
assert.match($('analysisTemplateHint').textContent, /只发送 template_id/);

// after reload, a still-existing selection is preserved; a vanished/bbox one falls back to default
renderAnalysisTemplateOptions();
assert.equal($('analysisTemplate').value, 'user_risk');
$('analysisTemplate').value = 'bbox_builtin';
renderAnalysisTemplateOptions();
assert.equal($('analysisTemplate').value, '');
"""
    _run_node(tmp_path, script)


def test_pf06_orchestrator_copy_selector_and_profile_id():
    for old in ("暂无消费端", "反馈→prompt 提案未接", "预留用途，当前无消费端"):
        assert old not in HTML
    assert "用于生成反馈校准的 prompt 草案" in HTML
    assert "applied=False" in HTML
    assert 'id="feedbackTuningProfile"' in HTML
    assert "只列出已启用、可用且用途含“统筹调度AI”的档案" in HTML
    assert "function renderFeedbackTuningProfileOptions()" in HTML
    f = _fn("renderFeedbackTuningProfileOptions")
    assert "p.enabled && p.usable !== false && p.tasks && p.tasks.orchestrator" in f
    assert "renderFeedbackTuningProfileOptions();" in _fn("renderProfiles")
    req = _fn("requestFeedbackTuningDraft")
    assert "pid ? { profile_id: pid } : {}" in req
    assert "草案使用的统筹调度 AI 档案" in _fn("renderFeedbackTuningDraft")
    assert "可选 profile_id" in HTML


def test_pf06_profile_filter_and_draft_body_node(tmp_path):
    script = _PRELUDE + r"""
const r892 = { profiles: [
  { id:'orch1', name:'统筹一', model:'m1', enabled:true, usable:true, tasks:{orchestrator:true} },
  { id:'risk1', name:'风险一', model:'m2', enabled:true, usable:true, tasks:{risk:true} },
  { id:'orchOff', name:'停用统筹', model:'m3', enabled:false, usable:true, tasks:{orchestrator:true} },
  { id:'orchNoKey', name:'无Key统筹', model:'m4', enabled:true, usable:false, tasks:{orchestrator:true} },
]};
const state = { live: true };
""" + _fn("renderFeedbackTuningProfileOptions") + r"""
renderFeedbackTuningProfileOptions();
const opts = $('feedbackTuningProfile').innerHTML;
assert.match(opts, /orch1/); assert.match(opts, /统筹一/);
assert.doesNotMatch(opts, /risk1/); assert.doesNotMatch(opts, /orchOff/); assert.doesNotMatch(opts, /orchNoKey/);
assert.match($('feedbackTuningProfileHint').textContent, /当前 1 个/);
"""
    script += _fn("requestFeedbackTuningDraft") + r"""
const __draftBodies = [];
global.r892 = r892; // function reads r892.prefs at call time
r892.prefs = { feedback_tuning_optin: true };
global.r892Json = async (url, method, body) => {
  __draftBodies.push({ url, method, body });
  return { applied:false, pending_confirmation:true, provider:{ profile_id:'orch1', model:'m1', status:'ready' }, ai:{ skipped:true, reason:'none' }, proposals:[] };
};
global.renderFeedbackTuningDraft = () => {};
(async () => {
  $('feedbackTuningProfile').value = 'orch1';
  await requestFeedbackTuningDraft();
  assert.equal(__draftBodies[0].url, '/api/feedback-tuning/draft');
  assert.equal(__draftBodies[0].method, 'POST');
  assert.equal(__draftBodies[0].body.profile_id, 'orch1');
  $('feedbackTuningProfile').value = '';
  await requestFeedbackTuningDraft();
  assert.deepEqual(__draftBodies[1].body, {});
  assert.equal('profile_id' in __draftBodies[1].body, false);
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
"""
    _run_node(tmp_path, script)


def test_settings_clear_saved_key_button_and_wiring():
    assert 'id="clearSavedApiKey"' in HTML and "清除已保存的 API Key" in HTML
    assert "$('clearSavedApiKey').addEventListener('click', clearSavedApiKey);" in HTML
    rs = _fn("renderSettings")
    assert "clearKeyBtn.hidden = !s.has_saved_key;" in rs
    assert "clearKeyBtn.disabled = !s.has_saved_key || !state.live;" in rs
    assert "clearSavedApiKey" in _fn("saveSettings")
    clear = _fn("clearSavedApiKey")
    assert "/api/settings/clear_api_key" in clear and "method: 'POST'" in clear
    assert "confirm(" in clear and "只清除" in clear and "环境变量" in clear
    assert "renderSettings(data.settings || state.settings || {})" in clear
    assert "已清除 configs/llm_config.json 中保存的 API Key" in clear
    assert "当前没有生效的 Key，将进入演示模式" in clear


def test_settings_clear_saved_key_node_confirm_and_reload(tmp_path):
    script = _PRELUDE + r"""
let settingsBusy = false;
let settingsLoadSeq = 0;
global.renderLocalWeightsNotice = () => {};
global.renderEnv = () => {};
global.fetch = async () => ({ ok: true, json: async () => ({ backend: 'mock' }) });
const state = { live: true, settings: { has_saved_key: true, has_api_key: true, key_source: 'file' } };
let confirms = 0, confirmMessage = '', apiCalls = [], errMessage = '';
global.confirm = (m) => { confirms += 1; confirmMessage = String(m); return true; };
global.api = async (url, opts) => {
  apiCalls.push({ url, opts });
  errMessage = '';
  return { ok:true, cleared:true, had_saved_key:true, note:'环境变量 SAFETY_LLM_API_KEY（若设置）仍然生效。', settings:{ has_saved_key:false, has_api_key:false, key_source:'none', base_url:'https://x', model:'m' } };
};
global.renderSettings = (s) => { state.settings = s; const b=$('clearSavedApiKey'); b.hidden=!s.has_saved_key; b.disabled=!s.has_saved_key || !state.live; };
global.loadAiOverview = () => {}; global.loadModelRef = () => {}; global.loadGatewayStatus = () => {};
global.humanErrorHtml = (e) => String(e && e.message || e);
""" + _fn("clearSavedApiKey") + r"""
(async () => {
  $('clearSavedApiKey').hidden = false; $('clearSavedApiKey').disabled = false;
  await clearSavedApiKey();
  assert.equal(confirms, 1);
  assert.match(confirmMessage, /确定清除 configs\/llm_config\.json/);
  assert.match(confirmMessage, /环境变量/);
  assert.equal(apiCalls.length, 1);
  assert.equal(apiCalls[0].url, '/api/settings/clear_api_key');
  assert.equal(apiCalls[0].opts.method, 'POST');
  assert.equal(apiCalls[0].opts.body, '{}');
  assert.equal(state.settings.has_saved_key, false);
  assert.equal($('clearSavedApiKey').hidden, true);
  assert.equal($('clearSavedApiKey').disabled, true);
  assert.match($('settingsMsg').innerHTML, /已清除 configs\/llm_config\.json 中保存的 API Key/);
  assert.match($('settingsMsg').innerHTML, /已重新读取设置/);
  assert.match($('settingsMsg').innerHTML, /SAFETY_LLM_API_KEY/);

  // cancellation must make no request
  state.settings = { has_saved_key:true, has_api_key:true };
  $('clearSavedApiKey').hidden = false; $('clearSavedApiKey').disabled = false;
  global.confirm = () => false;
  await clearSavedApiKey();
  assert.equal(apiCalls.length, 1);
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
"""
    _run_node(tmp_path, script)


def test_ui1_02_retention_note_is_not_clear_key():
    # UI1-02 original is retention_days/manual cleanup; do not silently conflate with credential endpoint.
    assert "保留天数" in HTML and "retention_auto" in HTML and "自动清理旧报告 / 上传" in HTML
    assert "仅作为清理脚本的参数；系统不会自动删除" not in HTML
    assert "清除已保存的 API Key" in HTML
