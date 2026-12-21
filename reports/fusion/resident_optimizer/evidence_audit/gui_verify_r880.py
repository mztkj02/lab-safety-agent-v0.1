"""r880: real-browser GUI verification against an isolated temp-copy Flask server.

Copies only ui/configs/versions/rules/memory into a TemporaryDirectory, serves it
on a free loopback port, and drives headless Edge via gui_probe_r880.mjs. The
browser's POSTs hit only this temp app. The real 8001 service is never contacted.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

AREA = Path(__file__).resolve().parent
ROOT = AREA.parents[3]
for _path in (str(ROOT / "src"), str(ROOT / "app")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from werkzeug.serving import make_server  # noqa: E402
from server import create_app  # noqa: E402

OUT = AREA / "gui_verify_r880.json"
RAW = AREA / "gui_probe_r880_raw.json"
PROBE = AREA / "gui_probe_r880.mjs"
NODE = Path(r"C:\Users\25486\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def copy_state(dst: Path) -> None:
    dst.mkdir(parents=True)
    for dirname in ("ui", "configs", "versions", "rules", "memory"):
        shutil.copytree(ROOT / dirname, dst / dirname)


def main() -> int:
    node = NODE if NODE.exists() else Path(shutil.which("node") or "")
    if not node or not Path(node).exists():
        print("node not found", file=sys.stderr)
        return 2
    if RAW.exists():
        RAW.unlink()
    root_state_before = {
        rel: sha(ROOT / rel) for rel in (
            "configs/strategy_current.json", "rules/lab_safety_rules.json",
            "src/shadow_evidence_store.py", "app/server.py", "ui/index.html",
        )
    }
    result = {
        "audit": "gui-verify-r880",
        "generated_at": datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds"),
        "scope": "headless Edge against disposable temp-copy Flask server on loopback; live 8001 never used",
        "server": {}, "browser": {}, "checks": {},
    }
    with tempfile.TemporaryDirectory(prefix="ea_gui_r880_") as td:
        copy_root = Path(td) / "proj"
        copy_state(copy_root)
        app = create_app(copy_root)
        port = free_port()
        cdp_port = free_port()
        server = make_server("127.0.0.1", port, app, threaded=True)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{port}/"
        result["server"] = {
            "base": base, "port": port, "cdp_port": cdp_port,
            "temp_copy": str(copy_root),
            "ui_sha256": sha(copy_root / "ui/index.html"),
            "initial_current": json.loads((copy_root / "configs/strategy_current.json").read_text(encoding="utf-8")).get("version"),
            "initial_n_versions": len(list((copy_root / "versions").glob("strategy_*.json"))),
        }
        try:
            for _ in range(50):
                try:
                    with urllib.request.urlopen(base + "api/status", timeout=1) as resp:
                        if resp.status == 200:
                            break
                except Exception:
                    time.sleep(0.1)
            env = os.environ.copy()
            env.update({
                "EA_GUI_BASE": base,
                "EA_GUI_OUT": str(AREA),
                "EA_GUI_CDP_PORT": str(cdp_port),
                "EA_GUI_PREFIX": "gui_verify_r880",
                "EA_GUI_JSON": str(RAW),
            })
            proc = subprocess.run(
                [str(node), str(PROBE)], cwd=str(AREA), env=env,
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180,
            )
            (AREA / "gui_probe_r880_stdout.txt").write_text(
                "STDOUT\n" + proc.stdout + "\nSTDERR\n" + proc.stderr, encoding="utf-8"
            )
            result["node"] = {"returncode": proc.returncode, "stdout_tail": proc.stdout[-3000:], "stderr_tail": proc.stderr[-3000:]}
            # mjs writes its raw JSON to a separate file; OUT is the curated summary.
            raw = json.loads(RAW.read_text(encoding="utf-8")) if RAW.exists() else {}
            result["browser"] = raw
        finally:
            server.shutdown()
            thread.join(timeout=5)
            temp_copy_final = {
                "current": json.loads((copy_root / "configs/strategy_current.json").read_text(encoding="utf-8")).get("version"),
                "n_versions": len(list((copy_root / "versions").glob("strategy_*.json"))),
            }
            snap = copy_root / "versions" / "rules_v0.9-rules-fast.json"
            final_rules = copy_root / "rules" / "lab_safety_rules.json"
            temp_copy_final["rules_equal_baseline_snapshot"] = final_rules.exists() and snap.exists() and final_rules.read_bytes() == snap.read_bytes()
            result["temp_copy_final"] = temp_copy_final
            if RAW.exists():
                raw = json.loads(RAW.read_text(encoding="utf-8"))
                result["checks"] = summarize(raw)
    root_state_after = {rel: sha(ROOT / rel) for rel in root_state_before}
    result["real_project"] = {
        "before": root_state_before, "after": root_state_after,
        "unchanged": root_state_before == root_state_after,
        "current": json.loads((ROOT / "configs/strategy_current.json").read_text(encoding="utf-8")).get("version"),
    }
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"file": str(OUT), **result["checks"], "real_project_unchanged": result["real_project"]["unchanged"]}, ensure_ascii=False, indent=2))
    return 0 if not result["node"]["returncode"] and not result["browser"].get("topLevelError") else 1


def summarize(raw: dict) -> dict:
    before = raw.get("checks", {}).get("beforePromote") or {}
    after_p = raw.get("checks", {}).get("afterPromote") or {}
    after_r = raw.get("checks", {}).get("afterRollback") or {}
    dialogs_p = raw.get("checks", {}).get("afterPromoteDialogs") or {}
    dialogs_r = raw.get("checks", {}).get("afterRollbackDialogs") or {}
    dialogs_re = raw.get("checks", {}).get("currentRollbackAgainDialogs") or {}
    settings = raw.get("checks", {}).get("settings") or {}
    mobile = raw.get("checks", {}).get("mobileVersions") or {}

    def card(x, version):
        return next((c for c in (x.get("cards") or []) if c.get("version") == version), None)

    def buttons(x):
        return [b for c in (x.get("cards") or []) for b in (c.get("buttons") or [])]

    baseline_0 = card(before, "v0.9-rules-fast")
    baseline_p = card(after_p, "v0.9-rules-fast")
    baseline_r = card(after_r, "v0.9-rules-fast")
    badges = {c.get("version"): " | ".join(c.get("badges") or []) for c in (before.get("cards") or [])}
    posts = [p for p in (raw.get("checks", {}).get("postsBeforeSettings") or []) if p.get("path")]
    post_responses = [p for p in (raw.get("checks", {}).get("postResponsesBeforeSettings") or []) if p.get("path")]
    return {
        "first_load": raw.get("checks", {}).get("firstLoad"),
        "before_count": before.get("count"),
        "before_current": before.get("stateCurrent"),
        "badges": badges,
        "baseline_before": baseline_0,
        "after_promote_count": after_p.get("count"),
        "after_promote_current": after_p.get("stateCurrent"),
        "after_promote_baseline": baseline_p,
        "after_promote_baseline_has_rollback": any(b.get("rollback") == "v0.9-rules-fast" for b in (baseline_p.get("buttons") or [])),
        "after_promote_dialogs": dialogs_p,
        "after_rollback_count": after_r.get("count"),
        "after_rollback_current": after_r.get("stateCurrent"),
        "after_rollback_baseline": baseline_r,
        "after_rollback_dialogs": dialogs_r,
        "current_version_rollback_dialogs": dialogs_re,
        "settings": settings,
        "post_requests": posts,
        "post_responses": post_responses,
        "mobile": {
            "count": mobile.get("count"), "docSW": mobile.get("docSW"), "innerW": mobile.get("innerW"),
            "sample_button": mobile.get("sampleButton"), "error": raw.get("checks", {}).get("mobileError"),
        },
        "console_count": len(raw.get("console") or []),
        "page_errors": raw.get("errors") or [],
        "top_level_error": raw.get("topLevelError"),
        "screenshots": [s.get("name") for s in raw.get("screenshots") or []],
        "promote_buttons": len([b for b in buttons(before) if b.get("promote")]),
        "rollback_buttons": len([b for b in buttons(before) if b.get("rollback")]),
    }


if __name__ == "__main__":
    raise SystemExit(main())
