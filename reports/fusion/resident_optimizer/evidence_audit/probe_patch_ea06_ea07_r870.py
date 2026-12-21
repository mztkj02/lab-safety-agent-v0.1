"""r870: validate the proposed EA-06/EA-07 patch on COPIES in a temp directory.

The real mainline file is never patched. Steps:
1. git apply the reviewed diff to a temp copy of src/shadow_evidence_store.py;
2. load that patched copy as sys.modules["shadow_evidence_store"] before importing server;
3. run existing evidence tests against the patched module (r852 with --runxfail).
Writes probe_patch_ea06_ea07_r870.json beside this script.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

AREA = Path(__file__).resolve().parent
ROOT = AREA.parents[3]
PATCH = AREA / "proposed_ea06_ea07_r870.diff"
OUT = AREA / "probe_patch_ea06_ea07_r870.json"
ORIGINAL = ROOT / "src" / "shadow_evidence_store.py"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    result = {
        "audit": "r870-proposed-patch-probe",
        "generated_at": datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds"),
        "note": "mainline not patched; this exercises only a temp copy of shadow_evidence_store.py",
        "original_sha256": sha(ORIGINAL),
        "patch_sha256": sha(PATCH),
        "patch_bytes": PATCH.stat().st_size,
    }
    with tempfile.TemporaryDirectory(prefix="ea_r870_patch_") as td:
        work = Path(td)
        (work / "src").mkdir()
        target = work / "src" / "shadow_evidence_store.py"
        shutil.copy2(ORIGINAL, target)
        subprocess.run(["git", "init", "-q"], cwd=work, check=True)
        applied = subprocess.run(["git", "apply", str(PATCH)], cwd=work, capture_output=True, text=True)
        result["temp_git_apply"] = {"returncode": applied.returncode, "stderr": applied.stderr.strip()}
        if applied.returncode != 0:
            OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            raise SystemExit(applied.returncode)
        result["patched_sha256"] = sha(target)
        result["patched_differs_from_original"] = result["patched_sha256"] != result["original_sha256"]

        # Import path exactly like the app/tests do (top-level module name), patched copy wins.
        sys.path.insert(0, str(ROOT / "src"))
        sys.path.insert(0, str(ROOT / "app"))
        spec = importlib.util.spec_from_file_location("shadow_evidence_store", target)
        module = importlib.util.module_from_spec(spec)
        sys.modules["shadow_evidence_store"] = module
        spec.loader.exec_module(module)
        result["loaded_module_file"] = str(Path(module.__file__).resolve())
        result["loaded_module_sha256"] = sha(Path(module.__file__))
        result["patched_confirmed"] = result["loaded_module_sha256"] == result["patched_sha256"]

        import pytest

        def run(name, args):
            code = pytest.main(args + ["-q", "-p", "no:cacheprovider", "--tb=short"])
            result[name] = {"pytest_exit": int(code), "args": args}
            return int(code)

        r831 = AREA / "test_evidence_gap_r831.py"
        r852 = AREA / "test_evidence_gap_r852.py"
        acceptance = AREA / "test_proposed_patch_ea06_ea07_r870.py"
        # All r831 tests should stay green with the patch.
        result["patched_r831_exit"] = run("r831_under_patch", [str(r831)])
        # Unchanged r852 guards + EA-07 must pass under --runxfail. EA-05 stays on the
        # known-unfixed list; EA-06's old test asserts the buggy API intermediate, so its
        # patched behavior is covered by the separate acceptance test below.
        result["patched_r852_excluding_EA05_exit"] = run(
            "r852_excluding_EA05_and_old_EA06_under_patch",
            ["--runxfail", str(r852), "-k", "not tail_truncation and not forged_audit"],
        )
        result["patched_acceptance_EA06_EA07_exit"] = run(
            "acceptance_EA06_EA07_under_patch", ["--runxfail", str(acceptance)]
        )
        # EA-05 is not addressed by this patch and should remain an expected failure.
        result["patched_r852_EA05_only_exit"] = run(
            "r852_EA05_only_under_patch", ["--runxfail", str(r852), "-k", "tail_truncation"]
        )
        # Existing mainline suites around the touched store/review loop.
        regress = [
            ROOT / "tests" / "test_shadow_evidence_store.py",
            ROOT / "tests" / "test_reviewloop_fix_r841.py",
            ROOT / "tests" / "test_alert_escalation.py",
            ROOT / "tests" / "test_selfevo_api_r791.py",
        ]
        result["patched_mainline_4files_exit"] = run(
            "mainline_4files_under_patch", [str(p) for p in regress]
        )
    result["final_original_sha256"] = sha(ORIGINAL)
    result["original_unchanged"] = result["final_original_sha256"] == result["original_sha256"]
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k.endswith("exit") or k in (
        "original_unchanged", "patched_confirmed", "patched_sha256", "patch_sha256")},
        ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
