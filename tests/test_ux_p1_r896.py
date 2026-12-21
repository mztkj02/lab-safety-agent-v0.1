"""r896 UX P1 回归：UX-01 手机顶栏 / UX-02 首屏收敛 / UX-03 模型配置单入口。

沿用 test_ui_logic_fixes_r896.py 的方式：
- 静态断言只读 ui/index.html；
- Node 行为断言把被改函数抽出来，塞进最小 DOM/state 桩运行（不启动 Flask/不联网）。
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


def _media_640() -> str:
    start = HTML.index("@media (max-width: 640px){")
    opening = HTML.index("{", start)
    depth = 0
    for i in range(opening, len(HTML)):
        if HTML[i] == "{":
            depth += 1
        elif HTML[i] == "}":
            depth -= 1
            if depth == 0:
                return HTML[opening + 1:i]
    raise AssertionError("640 媒体块未闭合")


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
    path = tmp_path / "ux_p1_case.cjs"
    path.write_text("'use strict';\n" + script, encoding="utf-8")
    out = subprocess.run([node, str(path)], capture_output=True, text=True,
                         encoding="utf-8", timeout=40)
    assert out.returncode == 0, (out.stdout or "") + (out.stderr or "")


_PRELUDE = r"""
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
"""


# --------------------------------------------------------------------------- UX-01
def test_ux01_mobile_topbar_hides_breadcrumb_and_contains_pills():
    css = _media_640()
    assert re.search(r"\.page-name\s*\{[^}]*display\s*:\s*none", css), "<=640 必须隐藏 .page-name"
    assert re.search(r"#costPill\s*\{[^}]*width\s*:\s*94px", css), "手机花费药丸需固定 94px 不再被长文案撑爆"
    assert re.search(r"#costPill\s*\{[^}]*overflow\s*:\s*hidden", css)
    assert "#costPill" in css and "min-width:0" in css


def test_ux01_cost_pill_has_compact_mobile_text(tmp_path):
    assert 'id="costPillText"' in HTML
    fn = _fn("renderCostPill")
    assert "matchMedia('(max-width:640px)')" in fn
    assert "$('costPillText')" in fn
    assert "r892UsdShort" in fn
    script = _PRELUDE + r"""
const mm = () => ({ matches: true });
global.matchMedia = mm;
global.window = { matchMedia: mm };
""" + _fn("r892Usd") + _fn("r892UsdShort") + _fn("renderCostPill") + r"""
$('costPill').title = '';
renderCostPill({execution:{est_cost_usd:0, unknown_cost_calls:0}, all:{est_cost_usd:0.0123}});
assert.equal($('costPillText').textContent, '本次 $0');
assert.equal($('costPill').textContent, '');
assert.doesNotMatch($('costPillText').textContent, /累计|est\./);
assert.match($('costPill').title, /不是账单/);
// 未知费用调用时仍要有提示（只截短宽度，不静默丢信息）。
renderCostPill({execution:{est_cost_usd:0.00003, unknown_cost_calls:2}, all:{est_cost_usd:1}});
assert.equal($('costPillText').textContent, '本次 <$0.01');
// title 里保留完整（含未知调用数）信息
assert.match($('costPill').title, /未知/);
"""
    _run_node(tmp_path, script)


# --------------------------------------------------------------------------- UX-02
def test_ux02_start_guide_collapsed_by_default_with_always_visible_toggle(tmp_path):
    section = re.search(r'<section[^>]*id="startGuide"[^>]*>', HTML).group(0)
    assert re.search(r'class="[^"]*collapsed', section), "初始 HTML 就应是折叠态（未跑 JS 也不闪展开）"
    btn = re.search(r'<button[^>]*id="startCollapse"[^>]*>', HTML).group(0)
    assert " hidden" not in btn and "hidden>" not in btn, "收起/展开按钮必须始终可用，不能只在已配置时显示"
    assert 'aria-controls="startGuideSteps"' in btn
    assert 'id="startGuideSteps"' in HTML
    # 旧规则会把全部 actions 藏掉（折叠态没 CTA）；新规则只藏非主 CTA。
    assert "#startGuide.collapsed .ux-steps,#startGuide.collapsed .ux-start-actions{display:none}" not in HTML
    css = HTML[HTML.index("<style>"):HTML.index("</style>")]
    assert "#startGuide.collapsed .ux-steps{display:none}" in css
    assert "#startGuide.collapsed .ux-start-actions button:not(#startGoSettings)" in css
    fn = _fn("renderStartGuide")
    assert "collapse.hidden = false" in fn
    assert "collapse.hidden = !configured" not in fn
    # Node: 没有 localStorage 记录时默认折叠；'0' 才是用户明确展开。
    script = _PRELUDE + r"""
let store = {};
const UX_START_COLLAPSED_KEY = 'labscope.uxStartCollapsed';
global.localStorage = { getItem: (k) => (k in store ? store[k] : null) };
""" + _fn("uxStartCollapsed") + r"""
assert.equal(uxStartCollapsed(), true);
store['labscope.uxStartCollapsed'] = '0';
assert.equal(uxStartCollapsed(), false);
store['labscope.uxStartCollapsed'] = '1';
assert.equal(uxStartCollapsed(), true);
"""
    _run_node(tmp_path, script)


def test_ux02_first_screen_removes_duplicate_mock_banner_and_reorders_upload_before_ai_guide():
    assert "box.hidden = true" in _fn("renderMockBanner"), "startGuide 状态条已承担模拟警示，首屏不再叠第二条黄条"
    # 上传区必须先于 AI 长引导（DOM 顺序=读屏顺序），DO NOT 用 CSS order 制造假提前。
    assert HTML.index('class="card source"') < HTML.index('id="aiVisionGuide"')
    assert HTML.index('id="dutyCockpit"') < HTML.index('class="card source"')
    assert HTML.index('id="startGuide"') < HTML.index('id="honestyBar"') < HTML.index('id="mockBanner"')
    # 保留一句 NO-GO + 模拟警示，且三步文案/CTA 都还在。
    for phrase in ("研究原型", "NO-GO", "不得替代正式安全评估", "三步开始", "接入视觉模型",
                   "用推荐模型（CommandCode DeepSeek V4.1 Flash）直接去填", "去配置模型",
                   "没配模型也能点「运行分析」"):
        assert phrase in HTML, phrase


def test_ux02_local_weights_notice_is_collapsible_details():
    fn = _fn("renderLocalWeightsNotice")
    assert "<details" in fn and "<summary" in fn
    assert "本地权重缺失，已跳过本地 YOLO（仅 VLM）" in HTML
    assert "box.hidden = false" in fn
    assert "local-weights-detail" in fn


# --------------------------------------------------------------------------- UX-03
def test_ux03_recommended_goes_to_new_profile_form_and_old_form_is_advanced_compat():
    g = _fn("goModelSettings")
    assert "openRecommendedProfile" in g
    assert "applyAiPreset" not in g, "推荐按钮不得再落到旧单模型表单"
    a = _fn("applyAiPreset")
    assert "openRecommendedProfile" in a, "AI 指引的预填按钮也应走新档案表单"
    new = _fn("openRecommendedProfile")
    for needle in ("selectTab($('tab-settings'))", "openProfileForm(null)", "$('profilePreset').value",
                   "applyProfilePreset()", "$('profileApiKey').focus()", "profileFormWrap"):
        assert needle in new, needle
    # 保存并测试仍复用既有函数，不改后端接口。
    assert "saveProfile(" in HTML and "profileSaveTest" in HTML
    # 旧表单被 details 折叠，summary 明确写高级兼容；三个旧 ID 仍保留（兼容脚本/测试）。
    m = re.search(r'<details[^>]*id="legacySettings"[^>]*>.*?</details>', HTML, re.S)
    assert m, "缺少折叠的 legacySettings"
    assert "<summary" in m.group(0) and "高级兼容" in m.group(0)
    assert " open" not in m.group(0).split(">", 1)[0], "旧表单默认必须折叠"
    for old_id in ('id="setProvider"', 'id="testSettings"', 'id="saveSettings"'):
        assert old_id in m.group(0)


def test_ux03_profiles_current_model_and_source_rendered(tmp_path):
    assert 'id="profilesCurrent"' in HTML
    assert "function renderProfilesCurrent" in HTML
    assert "renderProfilesCurrent()" in _fn("renderProfiles")
    assert "renderProfilesCurrent()" in _fn("renderSettings")
    assert "settings: null" in HTML
    script = _PRELUDE + _fn("renderProfilesCurrent") + r"""
const st = {live: true, settings: {has_api_key: true, model: 'glm-4v-flash', key_source: 'env'}};
global.state = st;
global.r892 = {profiles: []};
renderProfilesCurrent();
assert.match($('profilesCurrent').textContent, /glm-4v-flash/);
assert.match($('profilesCurrent').textContent, /模型设置|settings/);
assert.match($('profilesCurrent').textContent, /环境变量/);
st.settings = {has_api_key: false, model: 'gpt-4o-mini', key_source: ''};
r892.profiles = [{enabled:true, usable:true, tasks:{risk:true}, name:'风险档案A', model:'kimi-k3'}];
renderProfilesCurrent();
assert.match($('profilesCurrent').textContent, /风险档案A/);
assert.match($('profilesCurrent').textContent, /档案/);
r892.profiles = [];
renderProfilesCurrent();
assert.match($('profilesCurrent').textContent, /模拟模式/);
st.live = false;
renderProfilesCurrent();
assert.match($('profilesCurrent').textContent, /离线/);
"""
    _run_node(tmp_path, script)


def test_ux03_long_priority_explanation_folds_and_orchestrator_copy_is_consistent():
    m = re.search(r'<details[^>]*class="[^"]*r892-warnbox[^"]*"[^>]*>.*?</details>', HTML, re.S)
    assert m and "调度候选顺序" in m.group(0)
    assert 'class="r892-warnbox">说明：多模型档案' not in HTML
    assert "用于反馈→prompt 提案、路由兜底等" not in HTML
    # r896 final-integrations：PF-06 已把 orchestrator 接到 feedback draft。
    assert "当前无消费端" not in HTML and "暂无消费端" not in HTML
    assert "用于生成反馈校准的 prompt 草案" in HTML
    assert "applied=False" in HTML
    assert "统筹调度AI" in HTML
