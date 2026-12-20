"""r791: 自进化闸门/回滚回归（GUI真实验证 r799 发现的问题）。
- /api/promote：无 gate 的草案必须 400；accepted=True 才允许。
- /api/rollback：v0.13 待人工验收（active 但 gate=None）不可回滚；已过闸历史版本可回滚。
"""
import json, shutil, sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (str(ROOT / "app"), str(ROOT / "src")):
    if p not in sys.path:
        sys.path.insert(0, p)
flask = pytest.importorskip("flask")
from server import create_app  # noqa: E402


def _make_project(tmp_path: Path) -> Path:
    root = tmp_path / "proj"
    for sub in ("ui", "data", "configs", "versions", "memory", "rules"):
        (root / sub).mkdir(parents=True)
    (root / "ui" / "index.html").write_text("<html>ok</html>", encoding="utf-8")
    shutil.copy(ROOT / "configs" / "strategy_current.json", root / "configs")
    shutil.copy(ROOT / "rules" / "lab_safety_rules.json", root / "rules")
    (root / "versions" / "rules_v0.1.json").write_text(json.dumps({"version": "v0.1", "rules": []}), encoding="utf-8")
    # 声明的生产基线（带 -rules-fast 后缀）——回滚测试需要它在 versions/ 里
    base = ROOT / "versions" / "strategy_v0.9-rules-fast.json"
    if base.exists():
        shutil.copy(base, root / "versions")
        snap = ROOT / "versions" / "rules_v0.9-rules-fast.json"
        if snap.exists():
            shutil.copy(snap, root / "versions")
    return root


def _write_version(root: Path, version: str, *, status: str = "active", accepted=None, approved: str = "") -> None:
    cur = json.loads((root / "configs" / "strategy_current.json").read_text(encoding="utf-8"))
    cur["version"] = version
    entry = {"from": "v0.1", "to": version, "status": status, "changes": ["test"]}
    if accepted is not None:
        entry["dev_metrics"] = {"accepted": accepted}
    if approved:
        entry["approved_by"] = approved
    cur["change_log"] = [entry]
    (root / "versions" / f"strategy_{version}.json").write_text(json.dumps(cur, ensure_ascii=False), encoding="utf-8")


def test_promote_blocks_ungated_draft_and_allows_gated(tmp_path):
    root = _make_project(tmp_path)
    _write_version(root, "v0.10", status="draft", accepted=None)
    _write_version(root, "v0.11", status="active", accepted=True)
    client = create_app(root).test_client()
    bad = client.post("/api/promote", json={"version": "v0.10", "reviewer": "测试组员"})
    assert bad.status_code == 400 and "闸门" in bad.get_json()["error"]
    ok = client.post("/api/promote", json={"version": "v0.11", "reviewer": "测试组员"})
    assert ok.status_code == 200 and ok.get_json()["version"] == "v0.11"


def test_rollback_blocks_pending_v013_and_allows_gated_history(tmp_path):
    root = _make_project(tmp_path)
    _write_version(root, "v0.13", status="active", accepted=None, approved="agent_iteration_20261218（待人工验收）")
    _write_version(root, "v0.8", status="active", accepted=True, approved="auto_dev_loop")
    client = create_app(root).test_client()
    bad = client.post("/api/rollback", json={"version": "v0.13", "reviewer": "测试组员"})
    assert bad.status_code == 400
    ok = client.post("/api/rollback", json={"version": "v0.8", "reviewer": "测试组员"})
    assert ok.status_code == 200
    assert json.loads((root / "configs" / "strategy_current.json").read_text(encoding="utf-8"))["version"] == "v0.8"
    details = {d["version"]: d for d in client.get("/api/versions").get_json()["details"]}
    assert details["v0.13"]["can_rollback"] is False
    assert details["v0.8"]["current"] is True


def test_rollback_allows_declared_baseline_when_not_current(tmp_path):
    root = _make_project(tmp_path)
    _write_version(root, "v0.8", status="active", accepted=True, approved="auto_dev_loop")
    client = create_app(root).test_client()
    # 先把 current 切到 v0.8（模拟晋升），再回滚到基线 v0.9-rules-fast
    ok = client.post("/api/promote", json={"version": "v0.8", "reviewer": "测试组员"})
    assert ok.status_code == 200
    base = client.post("/api/rollback", json={"version": "v0.9-rules-fast", "reviewer": "测试组员"})
    assert base.status_code == 200
    assert json.loads((root / "configs" / "strategy_current.json").read_text(encoding="utf-8"))["version"] == "v0.9-rules-fast"
