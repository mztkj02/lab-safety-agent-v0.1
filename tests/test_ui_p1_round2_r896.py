"""r896 UI 第二轮 P1 回归：UI1-01 PPE 豁免回显 / UI1-02 保留天数 / UI4-18 UX-05 LLM 状态。

静态 + Node 抽函数 + 最小 DOM 桩；不启动 Flask/浏览器/联网。
"""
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
    path = tmp_path / "ui_p1_round2_case.cjs"
    path.write_text("'use strict';\n" + script, encoding="utf-8")
    out = subprocess.run([node, str(path)], capture_output=True, text=True,
                         encoding="utf-8", timeout=40)
    assert out.returncode == 0, (out.stdout or "") + (out.stderr or "")


_PRELUDE = r"""
const assert = require('node:assert/strict');
const __els = {};
function __esc(s) {
  return String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}
const esc = __esc;
function $el(id) {
  return __els[id] || (__els[id] = { id, textContent: '', innerHTML: '', hidden: false, className: '', focus() {} });
}
global.$ = $el;
"""


# --------------------------------------------------------------------------- UI1-01
def test_ppe_default_no_longer_silently_waives_and_copy_is_honest():
    box = re.search(r'<input[^>]*id="highRiskExperiment"[^>]*>', HTML).group(0)
    assert " checked" in box, "默认必须是高危管理（不豁免），不能再默认静默移走 PPE 缺失"
    assert "不算大问题" not in HTML
    hint = re.search(r'<p[^>]*id="highRiskHint"[^>]*>(.*?)</p>', HTML, re.S).group(1)
    assert "默认按高危管理" in hint and "豁免" in hint and "默认关闭" not in hint
    assert 'id="ppeExemptionNotice"' in HTML
    assert "ppeExemptionHtml" in _fn("renderResultSummary")
    assert "ppeExemptionMarkdown" in _fn("buildMarkdown")
    # 请求字段仍是 high_risk_experiment；checked=true 时服务端不会豁免。
    assert "fd.append('high_risk_experiment', $('highRiskExperiment').checked ? 'true' : 'false')" in HTML


def test_ppe_exemption_warning_and_details_are_rendered_safely(tmp_path):
    script = _PRELUDE + _fn("ppeExemptInfo") + _fn("ppeExemptionHtml") + r"""
const data = {summary: {ppe_exempted_count: 2}, ppe_exempted_findings: [
  {risk_type:'ppe_missing', severity:'medium', status:'confirmed', evidence:'<img src=x onerror=alert(1)>', location:'实验台', recommendation:'戴护目镜'},
  {risk_type:'ppe_missing', severity:'low', status:'pending', evidence:'未戴手套', location:'通风橱'}
]};
const h = ppeExemptionHtml(data);
assert.match(h, /已豁免 2 条 PPE 缺失（当前未标记高危）/);
assert.match(h, /<details/);
assert.match(h, /查看被豁免/);
assert.match(h, /戴护目镜/);
assert.match(h, /通风橱/);
assert.ok(!h.includes('<img src=x'), 'evidence 必须转义，不能注入');
assert.equal(ppeExemptionHtml({summary:{ppe_exempted_count:0}, ppe_exempted_findings:[]}), '');
// 旧报告只有 count 没有明细：仍要显示 warning，明细明确说未随报告保存。
const old = ppeExemptionHtml({summary:{ppe_exempted_count:1}});
assert.match(old, /已豁免 1 条 PPE 缺失/);
assert.match(old, /明细未随报告保存/);
"""
    _run_node(tmp_path, script)


def test_ppe_exemption_appears_in_markdown_report(tmp_path):
    script = _PRELUDE + _fn("ppeExemptInfo") + _fn("ppeExemptionMarkdown") + r"""
const data = {summary:{ppe_exempted_count:1}, ppe_exempted_findings:[
  {severity:'medium', status:'confirmed', evidence:'人员未戴护目镜', location:'实验台', recommendation:'戴护目镜'}
]};
const m = ppeExemptionMarkdown(data);
assert.match(m, /已豁免 1 条 PPE 缺失（当前未标记高危）/);
assert.match(m, /人员未戴护目镜/);
assert.match(m, /戴护目镜/);
assert.match(m, /PPE 豁免明细/);
assert.equal(ppeExemptionMarkdown({summary:{}, ppe_exempted_findings:[]}), '');
"""
    _run_node(tmp_path, script)


# --------------------------------------------------------------------------- UI1-02
def test_retention_auto_ui_has_real_cleanup_controls():
    assert "prefRetentionAuto" in HTML and "retention_auto" in HTML
    assert "自动清理旧报告 / 上传" in HTML
    for eid in ("cleanupBox", "retentionPreviewBtn", "retentionApplyBtn",
                "retentionSummary", "retentionMsg", "retentionLast", "recordsOpenCleanup"):
        assert f'id="{eid}"' in HTML, eid
    # No stale "manual only / no backend API" wording.
    assert "系统不会自动删除" not in HTML
    assert "仅作为清理脚本的参数" not in HTML
    assert "本页没有接后端删除 API" not in HTML
    assert "默认关闭" in HTML


def test_retention_buttons_are_bound_to_real_api_helpers(tmp_path):
    bind = _fn("bindR892")
    for marker in ("retentionPreviewBtn", "retentionApplyBtn", "previewRetention", "applyRetention"):
        assert marker in bind, marker
    assert "/api/retention/preview" in HTML and "/api/retention/run" in HTML
    assert "/api/retention/status" in HTML
    script = _PRELUDE + _fn("retentionBrief") + _fn("retentionLastText") + r"""
assert.match(retentionBrief({ok:true,dry_run:true,counts:{sessions_to_delete:1,uploads_to_delete:1,files_to_delete:2,bytes_to_delete:99,protected:3,skipped:4}}), /将清理 1 个旧报告目录、1 个上传目录/);
assert.match(retentionBrief({ok:true,dry_run:true,counts:{sessions_to_delete:1,uploads_to_delete:1}}), /预览（未删除）/);
assert.match(retentionBrief({ok:false,error:'nope'}), /清理未执行：nope/);
assert.match(retentionBrief({ok:true,dry_run:false,deleted:{sessions:1,uploads:0,files:2,bytes:99},counts:{protected:0,skipped:0}}), /已清理 1 个旧报告目录/);
assert.match(retentionLastText({last_run:{at:'2026-12-22T07:00:00+08:00',ok:true,deleted:{sessions:1,uploads:1}}}), /删除 1 个报告目录 \/ 1 个上传目录/);
assert.match(retentionLastText({}), /尚未运行/);
"""
    _run_node(tmp_path, script)


# --------------------------------------------------------------------------- UX-05 / UI4-18
def test_mock_skipped_llm_conflicts_are_normalized_but_real_failures_kept(tmp_path):
    script = _PRELUDE + _fn("traceUiConflicts") + _fn("traceLlmStatusText") + r"""
const failed = '风险分析 Agent 的模型调用失败，已回退为规则默认等级。';
const demo = '演示：未调用真实模型，按规则默认等级。';
// 新 agents.py 字段：mock/策略跳过
let t = {agent:'风险分析 Agent', llm_status:'skipped_not_enabled', llm_status_source:'mock_mode', llm_attempted:false, conflicts:['演示：未调用真实模型，按规则默认等级。']};
assert.deepEqual(traceUiConflicts(t, {mode:'mock'}), [demo]);
// 旧报告没有新字段：mock 模式下也把旧失败文案纠正为演示
let old = {agent:'风险分析 Agent', conflicts:[failed]};
assert.deepEqual(traceUiConflicts(old, {mode:'mock'}), [demo]);
// 真实异常必须保留“模型调用失败”
let real = {agent:'风险分析 Agent', llm_status:'failed_exception', llm_status_source:'exception:TimeoutError', llm_attempted:true, conflicts:[failed]};
assert.deepEqual(traceUiConflicts(real, {mode:'api'}), [failed]);
assert.match(traceLlmStatusText(real), /模型调用失败/);
// 规则建议通道
let rule = {agent:'风险分析 Agent', llm_status:'skipped_not_enabled', llm_attempted:false, conflicts:['处置建议模型调用失败，保留确定性规则建议。']};
assert.deepEqual(traceUiConflicts(rule, {mode:'api'}), ['演示：未调用真实模型，保留确定性规则建议。']);
assert.equal(traceLlmStatusText(t), demo);
assert.match(traceLlmStatusText({llm_status:'failed_exception'}), /模型调用失败/);
assert.match(traceLlmStatusText({llm_status:'ok'}), /成功/);
// 没有状态字段、api 模式下无法判断：不擅自改写真实失败。
assert.deepEqual(traceUiConflicts(old, {mode:'api'}), [failed]);
"""
    _run_node(tmp_path, script)


def test_thinking_and_timeline_share_llm_status_source_and_mock_model_calls_are_labeled():
    report = _fn("renderReport")
    assert "traceUiConflicts(t, data)" in report
    assert "traceLlmStatusText(t)" in report
    thinking = _fn("renderThinking")
    assert "traceUiConflicts(t, data)" in thinking
    assert "traceLlmStatusText(t)" in thinking
    assert "本次没有 analysis_errors（未记录到模型调用失败" not in thinking
    assert "模拟调用" in _fn("renderResultSummary") or "模拟调用" in _fn("buildMarkdown")
    assert "未真实调用" in _fn("buildMarkdown") or "未调用真实模型" in _fn("buildMarkdown")
