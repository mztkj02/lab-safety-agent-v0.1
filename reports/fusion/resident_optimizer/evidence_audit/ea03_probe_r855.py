"""Read-only EA-03 probe on a disposable temp project copy (r855).

Shows that the suffixed baseline v0.9-rules-fast stays in /api/versions after
promoting v0.8, is flagged can_rollback=True, and that rolling back to that
listed target actually restores the baseline. Never touches the real project
state or a live server.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

AREA = Path(__file__).resolve().parent
ROOT = AREA.parents[3]
for _path in (str(ROOT / "src"), str(ROOT / "app")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from server import create_app  # noqa: E402


def main() -> None:
    out = {}
    with tempfile.TemporaryDirectory() as td:
        root = Path(td) / "proj"
        root.mkdir()
        for dirname in ("configs", "versions", "rules", "memory"):
            shutil.copytree(ROOT / dirname, root / dirname)
        (root / "ui").mkdir()
        shutil.copy2(ROOT / "ui" / "index.html", root / "ui" / "index.html")
        (root / "data").mkdir()
        snap09 = json.loads((root / "versions" / "rules_v0.9-rules-fast.json").read_text(encoding="utf-8"))
        client = create_app(root).test_client()

        before = client.get("/api/versions").get_json()
        before_baseline = {d["version"]: d for d in before["details"]}["v0.9-rules-fast"]
        out["before_promote"] = {
            "current": before["current"],
            "n_versions": len(before["versions"]),
            "versions": before["versions"],
            "baseline": {
                "exists": before_baseline["exists"],
                "current": before_baseline["current"],
                "status": before_baseline["status"],
                "gate_accepted": before_baseline["gate_accepted"],
                "can_promote": before_baseline["can_promote"],
                "can_rollback": before_baseline["can_rollback"],
            },
        }
        promoted = client.post("/api/promote", json={"version": "v0.8", "reviewer": "r855-probe"})
        after = client.get("/api/versions").get_json()
        baseline = {d["version"]: d for d in after["details"]}["v0.9-rules-fast"]
        out["after_promote"] = {
            "promote_status": promoted.status_code,
            "current": after["current"],
            "n_versions": len(after["versions"]),
            "versions": after["versions"],
            "baseline": {
                "exists": baseline["exists"],
                "current": baseline["current"],
                "status": baseline["status"],
                "gate_accepted": baseline["gate_accepted"],
                "can_promote": baseline["can_promote"],
                "can_rollback": baseline["can_rollback"],
            },
        }
        restored = client.post(
            "/api/rollback", json={"version": "v0.9-rules-fast", "reviewer": "r855-probe"}
        )
        final = client.get("/api/versions").get_json()
        out["rollback_to_listed_baseline"] = {
            "status": restored.status_code,
            "body": restored.get_json(),
            "current_after": final["current"],
            "n_versions_after": len(final["versions"]),
            "rules_restored_equal_snapshot": (
                json.loads((root / "rules" / "lab_safety_rules.json").read_text(encoding="utf-8")) == snap09
            ),
        }
    out["real_self_evolution_sha256"] = hashlib.sha256(
        (ROOT / "src" / "self_evolution.py").read_bytes()
    ).hexdigest()
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
