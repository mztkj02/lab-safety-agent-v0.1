"""r866 UI 点击审计修复（r860 P1/P2/P3）。

P1 纠错反馈生成的草案没有 dev_metrics → can_promote=False；反馈卡不能再渲染必 400 的
   「确认并晋升为 vX」按钮，而应显示闸门提示 +（可撤回时）撤回按钮。后端不绕过闸门。
P2 can_withdraw=True 的 v0.14–v0.18 类草案在「策略版本」页加「撤回草案」按钮，
   复用 /api/rollback 的撤回语义（标 withdrawn + 撤回关联 case + 写复核账本）。
P3 报告下载文件名去重（report_id 已含 sample_id 时不再拼两次）。

全部在 tmp_path 隔离项目里跑；不读写真实 versions/configs/memory。
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / "app"), str(ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

pytest.importorskip("flask")
from server import create_app  # noqa: E402

UI = ROOT / "ui" / "index.html"
HTML = UI.read_text(encoding="utf-8")
GATE_HINT = "该草案需先通过开发集统计闸门（accepted=true）才能晋升；当前仅可撤回/查看"


# --------------------------------------------------------------------------- helpers
def _finding():
    return {
        "finding_id": "stable", "risk_type": "reagent_management", "status": "uncertain",
        "severity": "high", "confidence": 0.4,
        "evidence": "台面试剂未归位，标签不清", "recommendation": "现场核对并归位",
    }


def _make_project(tmp_path):
    root = tmp_path / "proj"
    for sub in ("ui", "configs", "versions", "memory", "rules", "reports/sessions"):
        (root / sub).mkdir(parents=True, exist_ok=True)
    shutil.copy(UI, root / "ui" / "index.html")
    shutil.copy(ROOT / "configs" / "strategy_current.json", root / "configs")
    shutil.copy(ROOT / "rules" / "lab_safety_rules.json", root / "rules")
    session = root / "reports" / "sessions" / "s1"
    session.mkdir(parents=True, exist_ok=True)
    report = {
        "sample_id": "s1", "generated_at": "2026-12-21T09:00:00+08:00",
        "findings": [_finding()],
    }
    (session / "s1_report.json").write_text(
        json.dumps(report, ensure_ascii=False), encoding="utf-8"
    )
    return root


def _feedback_payload(review_id="rev_r866"):
    return {
        "sample_id": "s1", "original_risk_type": "reagent_management",
        "correct_risk_type": "normal", "note": "r866：台面整洁，无试剂管理风险",
        "reviewer": "r866", "review_id": review_id,
    }


def _versions(client):
    payload = client.get("/api/versions").get_json()
    return payload, {d["version"]: d for d in payload["details"]}


# --------------------------------------------------------------------------- P1
def test_p1_feedback_draft_meta_blocks_promote_and_never_bypasses_gate(tmp_path):
    root = _make_project(tmp_path)
    client = create_app(root).test_client()
    resp = client.post("/api/feedback", json=_feedback_payload())
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["ok"] is True
    version = data["version"]
    vm = data["version_meta"]  # r866: 反馈卡据此渲染，不再无条件给出晋升按钮
    assert vm["version"] == version
    assert vm["can_promote"] is False
    assert vm["gate_accepted"] is None
    assert vm["status"] == "pending_human_confirmation"
    assert vm["can_withdraw"] is True
    assert vm["withdrawn"] is False

    # 后端闸门不变：没有 dev_metrics 的反馈草案仍然不能晋升（不绕过闸门）。
    blocked = client.post("/api/promote", json={"version": version, "reviewer": "r866"})
    assert blocked.status_code == 400
    assert "未通过开发集统计闸门" in blocked.get_json()["error"]
    payload, details = _versions(client)
    assert payload["current"] == "v0.9-rules-fast"
    assert details[version]["can_promote"] is False
    assert details[version]["can_withdraw"] is True

    # 同 review_id 幂等重放也返回真实的 version_meta（卡片刷新后仍不出现晋升按钮）。
    again = client.post("/api/feedback", json=_feedback_payload())
    assert again.status_code == 200
    again_json = again.get_json()
    assert again_json.get("idempotent") is True
    assert again_json["version_meta"]["can_promote"] is False
    assert again_json["version_meta"]["can_withdraw"] is True


def test_p2_withdraw_via_rollback_cleans_draft_case_and_keeps_current(tmp_path):
    root = _make_project(tmp_path)
    client = create_app(root).test_client()
    data = client.post("/api/feedback", json=_feedback_payload()).get_json()
    version = data["version"]
    current_before = (root / "configs" / "strategy_current.json").read_bytes()
    rules_before = (root / "rules" / "lab_safety_rules.json").read_bytes()

    # 无确认人 → 400 且不撤回（UI prompt 为空也取消）。
    no_reviewer = client.post("/api/rollback", json={"version": version})
    assert no_reviewer.status_code == 400
    _, details = _versions(client)
    assert details[version]["withdrawn"] is False and details[version]["can_withdraw"] is True

    # UI「撤回草案」按钮调用的同一端点。
    rolled = client.post("/api/rollback", json={"version": version, "reviewer": "r866"})
    assert rolled.status_code == 200
    rj = rolled.get_json()
    assert rj["ok"] is True and rj["withdrawn"] is True and rj["status"] == "withdrawn"
    assert rj["withdraw_evidence"]["ok"] is True
    assert (root / "configs" / "strategy_current.json").read_bytes() == current_before
    assert (root / "rules" / "lab_safety_rules.json").read_bytes() == rules_before

    payload, details = _versions(client)
    assert payload["current"] == "v0.9-rules-fast"
    after = details[version]
    assert after["status"] == "withdrawn" and after["withdrawn"] is True
    assert after["can_withdraw"] is False and after["can_promote"] is False
    cases = json.loads((root / "memory" / "cases.json").read_text(encoding="utf-8"))
    assert cases and all(c.get("withdrawn") is True for c in cases)


def test_gate_accepted_draft_still_exposes_can_promote_true(tmp_path):
    """对照：真过闸门（dev_metrics.accepted=true）的草案仍可晋升，UI 条件不是一刀切隐藏。"""
    root = _make_project(tmp_path)
    strategy = json.loads((root / "configs" / "strategy_current.json").read_text(encoding="utf-8"))
    strategy["version"] = "v0.91"
    strategy["change_log"] = [{
        "from": "v0.9-rules-fast", "to": "v0.91", "status": "promoted_pending_confirmation",
        "changes": ["r866 test"], "dev_metrics": {"accepted": True, "gate": "dev_set_ab"},
    }]
    (root / "versions" / "strategy_v0.91.json").write_text(
        json.dumps(strategy, ensure_ascii=False), encoding="utf-8"
    )
    client = create_app(root).test_client()
    _, details = _versions(client)
    assert details["v0.91"]["gate_accepted"] is True
    assert details["v0.91"]["can_promote"] is True
    assert details["v0.91"]["can_withdraw"] is False


def test_p1_ui_only_renders_promote_inline_when_backend_meta_allows():
    # 反馈卡读取 /api/feedback 的 version_meta，而不是默认存在晋升按钮。
    assert "const fbMeta = data.version_meta || {};" in HTML
    assert "const canPromote = fbMeta.can_promote === true;" in HTML
    assert "const canWithdraw = fbMeta.can_withdraw === true;" in HTML
    assert GATE_HINT in HTML
    # promoteInline 只出现在 canPromote 的三元分支里；无其他无条件渲染点。
    assert HTML.count('id="promoteInline"') == 1
    assert re.search(
        r"canPromote\s*\n?\s*\?\s*`<button class=\"secondary\" id=\"promoteInline\">",
        HTML,
    ), "promoteInline 必须受 canPromote 条件保护"
    # 不可晋升时仍给撤回入口（仅 can_withdraw=true 时渲染）。
    assert 'id="withdrawInline"' in HTML
    assert re.search(r"canWithdraw \? '<button class=\"ghost\" id=\"withdrawInline\">", HTML)
    assert "if (inline) inline.addEventListener('click', () => promote(data.version));" in HTML
    assert "withdrawDraft(data.version)" in HTML
    assert "await withdrawDraft" in HTML


def test_p2_versions_page_renders_withdraw_button_from_can_withdraw():
    assert "if (d.can_withdraw) actions.push(`<button class=\"ghost\" data-withdraw=\"${esc(v)}\">撤回草案</button>`);" in HTML
    assert "box.querySelectorAll('[data-withdraw]').forEach" in HTML
    assert "async function withdrawDraft(version)" in HTML
    # withdrawDraft 走既有 /api/rollback 端点（服务端对 can_withdraw 草案执行撤回语义）。
    m = re.search(r"async function withdrawDraft\(version\) \{(.*?)\n\}", HTML, re.S)
    assert m, "missing withdrawDraft"
    body = m.group(1)
    assert "fetch('/api/rollback'" in body
    assert "if (!data.withdrawn) throw new Error" in body
    assert "await refreshVersions();" in body
    # 已撤回的草案不再提示“不可晋升（未过闸门）”，徽标优先显示「已撤回」。
    assert "if (d.withdrawn || d.status === 'withdrawn') return '已撤回';" in HTML
    assert "else if (!d.withdrawn) actions.push('<span class=\"hint\">不可晋升（未过闸门）</span>');" in HTML


# --------------------------------------------------------------------------- P3
def _node():
    exe = shutil.which("node")
    if exe:
        return exe
    bundled = Path(r"C:\Users\25486\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe")
    return str(bundled) if bundled.is_file() else None


def test_p3_download_base_name_dedupes_sample_id():
    m = re.search(r"function reportDownloadBaseName\(sampleId, reportId\) \{.*?\n\}", HTML, re.S)
    assert m, "missing reportDownloadBaseName"
    cases = [
        ["synth_ppe_missing_01", "20261211_103051_synth_ppe_missing_01", "20261211_103051_synth_ppe_missing_01"],
        ["synth_ppe_missing_02", "20261211_110058_348889_synth_ppe_missing_02", "20261211_110058_348889_synth_ppe_missing_02"],
        ["s1", "20261211_103051_s1", "20261211_103051_s1"],
        ["s1", "rid_only", "rid_only_s1"],
        ["s1", "", "s1"],
        ["", "rid_only", "rid_only"],
        ["", "", "report"],
        ["s1", "s1", "s1"],
    ]
    node = _node()
    if node is None:
        pytest.skip("node 不可用，跳过 JS 纯函数执行（静态接线另有断言）")
    script = "\n".join([
        m.group(0),
        f"const cases = {json.dumps(cases, ensure_ascii=False)};",
        "console.log(JSON.stringify(cases.map(([s, r]) => reportDownloadBaseName(s, r))));",
    ])
    out = subprocess.run([node, "-e", script], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert out.returncode == 0, out.stderr
    assert json.loads(out.stdout) == [c[2] for c in cases]


def test_p3_download_uses_deduped_base_name_in_all_three_paths():
    assert HTML.count("const baseName = reportDownloadBaseName(sampleId, reportId);") == 1
    # 旧的 `${reportId ? reportId + '_' : ''}${sampleId}_report` 拼接已全部移除。
    assert "${reportId ? reportId + '_' : ''}${sampleId}_report" not in HTML
    assert "a.download = `${baseName}_report.md`;" in HTML
    assert "name = `${baseName}_report.md`;" in HTML
    assert "name = `${baseName}_report.json`;" in HTML


def test_p3_server_attachment_name_also_dedupes_sample_id(tmp_path):
    """服务端 /api/report/<sample>?format=md 的 Content-Disposition 同样不再重复 sample_id。"""
    root = _make_project(tmp_path)
    sample_id = "synth_ppe_missing_01"
    report_id = f"20261221_130000_123456_{sample_id}"
    session = root / "reports" / "sessions" / report_id
    session.mkdir(parents=True)
    report = {
        "sample_id": sample_id, "report_id": report_id,
        "generated_at": "2026-12-21T13:00:00+08:00", "findings": [_finding()],
    }
    (session / f"{sample_id}_report.json").write_text(
        json.dumps(report, ensure_ascii=False), encoding="utf-8"
    )
    (session / f"{sample_id}_report.md").write_text("# 安全分析报告\n", encoding="utf-8")
    client = create_app(root).test_client()

    resp = client.get(f"/api/report/{sample_id}?report_id={report_id}&format=md")
    assert resp.status_code == 200
    disposition = resp.headers.get("Content-Disposition", "")
    assert f"{report_id}_report.md" in disposition
    assert f"{report_id}_{sample_id}_report.md" not in disposition

    # 旧式 report_id 不含 sample_id 时仍保留 sample_id，避免不同样本同名。
    legacy_id = "legacy_rid_001"
    legacy = root / "reports" / "sessions" / legacy_id
    legacy.mkdir(parents=True)
    legacy_report = dict(report, report_id=legacy_id)
    (legacy / f"{sample_id}_report.json").write_text(
        json.dumps(legacy_report, ensure_ascii=False), encoding="utf-8"
    )
    (legacy / f"{sample_id}_report.md").write_text("# 安全分析报告\n", encoding="utf-8")
    resp2 = client.get(f"/api/report/{sample_id}?report_id={legacy_id}&format=md")
    assert resp2.status_code == 200
    assert f"{legacy_id}_{sample_id}_report.md" in resp2.headers.get("Content-Disposition", "")
