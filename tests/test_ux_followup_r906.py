import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_first_login_password_change_is_wired_end_to_end():
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    admin = (ROOT / "src" / "account_admin_templates_r906.py").read_text(encoding="utf-8")
    # Admin create and reset both mark the handed-over password as temporary.
    assert admin.count("must_change_password: true") >= 2
    # Main UI blocks normal work on the flag, offers only change-password or logout, then reloads.
    for marker in ('id="mustChangePwd"', 'if (user && user.must_change_password) openMustChangePwd();',
                   "fetch('/api/auth/change_password'", "e.preventDefault()"):
        assert marker in html
    assert "if (initialUser && initialUser.must_change_password)" in html


def test_analysis_wait_shows_elapsed_time_and_cancel_hint():
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    assert "分析中 · 已用 " in html
    assert "analyzeTick = setInterval" in html and "clearInterval(analyzeTick)" in html
    assert "取消等待" in html and "模型与接口" in html


def test_audit_actor_disambiguates_same_display_name_by_username():
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    assert "name + ' (@' + a.username + ')'" in html


def test_first_use_guide_covers_model_choice_material_run_and_review():
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    start = re.search(r'<section id="startGuide".*?</section>', html, re.S).group(0)
    flow = ["确认模型/接口", "选素材", "运行分析", "复核"]
    assert all(token in start for token in flow)
    assert [start.index(token) for token in flow] == sorted(start.index(token) for token in flow)
    assert "确认模型与接口" in start
    assert 'id="startGoReview" data-go="events"' in start
    assert "最后一步：复核" in start
    guide = html[html.index('<dialog id="guide"'):html.index("</dialog>", html.index('<dialog id="guide"'))]
    for step in ("1. 确认模型与接口", "2. 选择素材", "3. 运行分析", "4. 复核"):
        assert step in guide
    assert "值班复核人" in guide and "查看详情" in guide


def test_review_queue_highlights_pending_cards_and_names_the_next_step():
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    assert 'id="eventReviewHint"' in html
    for phrase in ("等待值班处理", "为什么需要复核 / 画面与证据 / 处理建议", "值班复核人", "查看详情"):
        assert phrase in html
    assert ".review-card.needs-review{background:#fffdf8}" in html
    render = html[html.index("function renderEvents()"):html.index("async function loadMoreEvents()", html.index("function renderEvents()"))]
    assert "state.events.map(event =>" in render
    assert "needsReview ? ' needs-review' : ''" in render
    assert ".sort(" not in render
    assert 'role="region" aria-label="安全事件复核列表"' in render


def test_dialog_focus_trap_mobile_targets_and_tab_switch_focus_guards():
    html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
    assert "function trapDialogFocus(dlg)" in html
    assert "document.querySelectorAll('dialog').forEach(trapDialogFocus);" in html
    boot_at = html.index("async function boot() {")
    assert html.index("document.querySelectorAll('dialog').forEach(trapDialogFocus);", boot_at) < html.index(
        "const initialUser = await loadAccount();", boot_at), "强制改密首屏会在 bindWorkspace 前返回，焦点闭环必须更早启用"
    assert "e.shiftKey && (document.activeElement === first || document.activeElement === dlg)" in html
    assert "!e.shiftKey && document.activeElement === last" in html
    assert "textarea:not([disabled]),summary,[tabindex]:not([tabindex=\"-1\"])" in html
    assert "const focusInPanel = !!document.activeElement?.closest?.('.panel');" in html
    assert "$('panel-' + tab.dataset.panel).focus({preventScroll:true})" in html
    for css in (".icon-only{min-width:44px;min-height:44px}", ".tab{min-height:44px}",
                ".topbar .pill,dialog .dialog-body button,dialog .dialog-foot button{min-height:44px}"):
        assert css in html
