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
