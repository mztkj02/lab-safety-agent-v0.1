#!/usr/bin/env python3
"""Build the week-1 release manifest without changing project core code."""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


RELEASE = Path(__file__).resolve().parent
ROOT = RELEASE.parents[1]
EVIDENCE_DIR = RELEASE / "evidence"
RELEASE_ID = "week1-20261218"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run(command: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(command, cwd=ROOT, capture_output=True, check=True)


def source_snapshot() -> dict:
    commit = run(["git", "rev-parse", "HEAD"]).stdout.decode("utf-8").strip()
    branch = run(["git", "branch", "--show-current"]).stdout.decode("utf-8").strip()
    diff = run([
        "git", "diff", "--binary", "--full-index", "--no-ext-diff",
        "--no-textconv", "--no-color", "HEAD",
    ]).stdout
    patch_path = RELEASE / "source_changes.patch"
    patch_path.write_bytes(diff)
    status = run(["git", "status", "--porcelain=v1", "--untracked-files=normal"]).stdout.decode("utf-8")
    status_path = RELEASE / "source_status.txt"
    status_path.write_text(status, encoding="utf-8")
    return {
        "commit": commit,
        "branch": branch,
        "dirty": bool(diff or status),
        "tracked_diff_sha256": hashlib.sha256(diff).hexdigest(),
        "tracked_diff_patch": "source_changes.patch",
        "tracked_diff_patch_sha256": sha256(patch_path),
        "status_output_file": "source_status.txt",
        "status_output_sha256": sha256(status_path),
        "note": "diff hash covers tracked changes only; untracked paths are listed in source_status.txt",
    }


def package_version(name: str) -> str | None:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


def environment_snapshot() -> dict:
    names = [
        "flask", "opencv-python", "pillow", "onnxruntime",
        "rapidocr-onnxruntime", "pytest", "ultralytics", "supervision",
        "trackers", "torch",
    ]
    cuda_build = None
    cuda_available = None
    torch_version = None
    try:
        import torch

        torch_version = torch.__version__
        cuda_build = torch.version.cuda
        cuda_available = torch.cuda.is_available()
    except Exception:
        pass
    return {
        "python": sys.version,
        "platform": platform.platform(),
        "packages": {name: package_version(name) for name in names},
        "torch_version": torch_version,
        "torch_cuda_build": cuda_build,
        "torch_cuda_available": cuda_available,
    }


def file_record(path: Path, *, category: str, claim: str, status: str = "present") -> dict:
    exists = path.is_file()
    return {
        "path": path.relative_to(ROOT).as_posix(),
        "category": category,
        "claim": claim,
        "status": status if exists else "missing",
        "bytes": path.stat().st_size if exists else None,
        "sha256": sha256(path) if exists else None,
    }


def evidence_records() -> list[dict]:
    rows = [
        ("reports/release/evidence/snapshots/acceptance_status.20261218.md", "acceptance", "release-time snapshot of detailed acceptance ruling and limitations"),
        ("reports/release/evidence/snapshots/task_board.20261218.md", "acceptance", "release-time snapshot of week task board and T21 release boundary"),
        ("reports/chemeq25_v3/SUMMARY.md", "detector", "ChemEq25 independent test metrics and split"),
        ("reports/chemeq25_v3/manifest.json", "detector", "ChemEq25 training/evaluation provenance"),
        ("reports/chemeq25_v3/WEAK_CLASS_PLAN.md", "detector", "weak-class plan and blind gate"),
        ("reports/chemeq25_v3/test_nodup/metrics.json", "detector", "near-duplicate-excluded detector metrics"),
        ("reports/chemeq25_router_audit/REPORT.md", "runtime", "router/taxonomy/union audit"),
        ("reports/chemeq25_router_audit/TAXONOMY_ACCEPTANCE.md", "runtime", "25/25 taxonomy mapping acceptance"),
        ("reports/chemeq25_risk_consumption/REPORT.md", "runtime", "risk consumption safety fixes and regression"),
        ("reports/chemeq25_risk_consumption/pytest_full.txt", "regression", "latest full pytest raw log"),
        ("reports/data_integrity/FINAL_REPORT.md", "data", "90-class clean split leakage audit"),
        ("reports/combined_expert_perf_retest/REPORT.md", "performance", "75-image CPU/CUDA performance and fallback retest"),
        ("reports/combined_expert_perf_retest/benchmark_cpu_combined.json", "performance", "CPU combined benchmark raw result"),
        ("reports/combined_expert_perf_retest/benchmark_cuda_combined.json", "performance", "CUDA combined benchmark raw result"),
        ("reports/combined_expert_perf_retest/fallback_cpu_missing_config.json", "performance", "CPU missing-config fallback evidence"),
        ("reports/combined_expert_perf_retest/fallback_cpu_bad_branch_weight.json", "performance", "CPU bad-branch-weight fallback evidence"),
        ("reports/combined_expert_perf_retest/fallback_cuda_missing_config.json", "performance", "CUDA missing-config fallback evidence"),
        ("reports/combined_expert_perf_retest/fallback_cuda_bad_branch_weight.json", "performance", "CUDA bad-branch-weight fallback evidence"),
        ("reports/streaming/benchmark_real_yolo_realtime_fixed2/README.md", "streaming", "116-frame 9.711 FPS event-validation PASS"),
        ("reports/streaming/benchmark_real_yolo_realtime_fixed2/summary.json", "streaming", "benchmark gates, events and limitations"),
        ("reports/streaming/benchmark_real_yolo_realtime_fixed2/video_ppe_persist.json", "streaming", "single-case raw streaming result"),
        ("reports/acceptance/ppe_realtime_final/manifest.json", "acceptance", "acceptance runner passed manifest; sensor unavailable"),
        ("reports/acceptance/ppe_realtime_final/events.json", "acceptance", "acceptance runner events"),
        ("reports/acceptance/ppe_realtime_final/evidence.jsonl", "acceptance", "acceptance runner frame evidence"),
        ("reports/acceptance/rollback_pointer.json", "rollback", "previous/current acceptance pointer"),
        ("reports/acceptance/last_pass.json", "rollback", "latest acceptance pass pointer"),
        ("reports/risk_parallel/real_ehs_label_review_summary.md", "data", "45-image label review and 27 disputes"),
        ("reports/risk_parallel/real_ehs_label_review.csv", "data", "per-image label review"),
        ("reports/risk_parallel/real_ehs_label_disputes.csv", "data", "27 disputes including 8 high priority"),
        ("reports/risk_parallel/real_ehs_clear_verified_final2/metrics.json", "probe", "19-image clear EHS probe; not blind acceptance"),
        ("reports/risk_parallel/normal30_final2/metrics.json", "probe", "30-image normal probe; FPR 13.33%"),
        ("reports/risk_parallel/real_ehs_blind_v1/metrics.json", "blind_v1", "FAIL: 19 images, 8 FN, 42.11% miss rate"),
        ("reports/risk_parallel/real_ehs_blind_v1/metrics.md", "blind_v1", "blind_v1 metrics and per-class results"),
        ("reports/risk_parallel/real_ehs_blind_v1/comparison.md", "blind_v1", "blind_v1 comparison and cost"),
        ("reports/risk_parallel/real_ehs_blind_v1/comparison.json", "blind_v1", "blind_v1 machine-readable comparison"),
        ("reports/risk_parallel/real_ehs_blind_v1/multi/run_manifest.json", "blind_v1", "blind_v1 commit/diff/weights/data provenance"),
    ]
    records = []
    for relative, category, claim in rows:
        path = ROOT / relative
        records.append(file_record(path, category=category, claim=claim))
        if not path.is_file():
            raise FileNotFoundError(f"required release evidence is missing: {relative}")
    return records


def model_records() -> list[dict]:
    rows = [
        ("models/lab_items_yolo.pt", "default 90-class lab-item detector"),
        ("models/chemeq25_yolo11n.pt", "ChemEq25 25-class equipment expert, opt-in"),
        ("models/yolo11n.pt", "streaming benchmark person detector"),
        ("models/heinsight_chemical.pt", "HeinSight chemical-phase model"),
    ]
    records = []
    for relative, role in rows:
        path = ROOT / relative
        if not path.is_file():
            raise FileNotFoundError(f"required model weight is missing: {relative}")
        record = file_record(path, category="model_weight", claim=role)
        record["role"] = role
        records.append(record)
    return records


def config_records() -> list[dict]:
    rows = [
        ("models/lab_items_yolo.expert_router.json", "default expert router"),
        ("models/lab_items_yolo.expert_router_cpu.json", "default CPU expert router"),
        ("models/lab_items_yolo.expert_router_chemeq25.json", "ChemEq25 opt-in combined config"),
        ("models/lab_items_yolo.thresholds.json", "runtime per-class thresholds"),
        ("configs/strategy_current.json", "current strategy; approved=false"),
        ("configs/tracking.json", "tracking configuration"),
        ("configs/streaming.json", "streaming configuration"),
        ("requirements.txt", "base dependency declaration"),
        ("requirements-streaming.txt", "optional streaming dependency declaration"),
    ]
    records = []
    for relative, role in rows:
        path = ROOT / relative
        if not path.is_file():
            raise FileNotFoundError(f"required release config is missing: {relative}")
        record = file_record(path, category="config", claim=role)
        record["role"] = role
        records.append(record)
    return records


def plugin_records() -> list[dict]:
    plugin_root = ROOT / "plugins" / "dsh-team-chat"
    required = [
        "index.js",
        "client.js",
        "package.json",
        "cordis.patch.yml",
        "icon.svg",
        "test_broadcast.mjs",
        "test_autocomplete.mjs",
        "docs/DETAIL.md",
        "locale/zh.json",
        "locale/en.json",
    ]
    records = []
    for relative in required:
        path = plugin_root / relative
        if not path.is_file():
            raise FileNotFoundError(f"required plugin source is missing: plugins/dsh-team-chat/{relative}")
        record = file_record(path, category="plugin_source", claim="self-contained DSH team-chat plugin source")
        record["role"] = "team-chat plugin"
        records.append(record)
    return records


def release_file_records() -> list[dict]:
    excluded = {"release_manifest.json", "SHA256SUMS.txt"}
    records = []
    for path in sorted(RELEASE.rglob("*")):
        if not path.is_file() or path.name in excluded:
            continue
        if path.name.endswith(".zip.sha256"):
            continue
        if "rollback_backup" in path.parts or "__pycache__" in path.parts:
            continue
        if path.suffix.lower() in {".zip", ".pyc"}:
            continue
        records.append({
            "path": path.relative_to(RELEASE).as_posix(),
            "bytes": path.stat().st_size,
            "sha256": sha256(path),
        })
    return records


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    generated_at = datetime.now(timezone.utc).isoformat()
    source = source_snapshot()
    environment = environment_snapshot()
    evidence = evidence_records()
    models = model_records()
    configs = config_records()
    plugin_files = plugin_records()

    freeze = run([sys.executable, "-m", "pip", "freeze"]).stdout.decode("utf-8")
    (RELEASE / "requirements-resolved.txt").write_text(freeze, encoding="utf-8")
    write_json(RELEASE / "environment.json", environment)

    weight_lines = [f"{row['sha256']}  {row['path']}" for row in models]
    (RELEASE / "MODEL_WEIGHTS_SHA256.txt").write_text("\n".join(weight_lines) + "\n", encoding="utf-8")

    blind_metrics_path = ROOT / "reports/risk_parallel/real_ehs_blind_v1/metrics.json"
    blind_metrics = json.loads(blind_metrics_path.read_text(encoding="utf-8"))["real_ehs_blind_v1"]
    blind_summary = {
        "status": "FAIL",
        "sample_count": blind_metrics["sample_count"],
        "totals": blind_metrics["totals"],
        "sample_miss_rate": blind_metrics["sample_miss_rate"],
        "risk_conditional_recall": blind_metrics["risk_conditional_recall"],
        "macro": blind_metrics["macro"],
        "micro": blind_metrics["micro"],
        "note": "frozen and run once; do not tune or rerun on blind_v1",
    }

    write_json(EVIDENCE_DIR / "manifest.json", {
        "release_id": RELEASE_ID,
        "generated_at": generated_at,
        "source": source,
        "evidence": evidence,
    })

    release_files = release_file_records()
    manifest = {
        "release_id": RELEASE_ID,
        "generated_at": generated_at,
        "project_root": str(ROOT),
        "source": source,
        "environment": environment,
        "overall_acceptance_passed": False,
        "release_decision": "NO-GO",
        "blind_v1": blind_summary,
        "models": models,
        "configs": configs,
        "plugin_files": plugin_files,
        "evidence_manifest": "evidence/manifest.json",
        "release_files": release_files,
        "notes": [
            "This bundle includes documentation, evidence, screenshots and the self-contained team-chat plugin; core project code and weights are not duplicated.",
            "Hash verification does not imply safety acceptance.",
            "The working tree was dirty at packaging time; T11 frozen-build regression remains open.",
        ],
    }
    write_json(RELEASE / "release_manifest.json", manifest)

    sum_rows = []
    for path in sorted(RELEASE.rglob("*")):
        if not path.is_file() or path.name == "SHA256SUMS.txt":
            continue
        if path.name.endswith(".zip.sha256"):
            continue
        if "rollback_backup" in path.parts or "__pycache__" in path.parts:
            continue
        if path.suffix.lower() in {".zip", ".pyc"}:
            continue
        sum_rows.append(f"{sha256(path)}  {path.relative_to(RELEASE).as_posix()}")
    (RELEASE / "SHA256SUMS.txt").write_text("\n".join(sum_rows) + "\n", encoding="utf-8")

    print(json.dumps({
        "release_id": RELEASE_ID,
        "generated_at": generated_at,
        "source_commit": source["commit"],
        "dirty": source["dirty"],
        "tracked_diff_sha256": source["tracked_diff_sha256"],
        "evidence_files": len(evidence),
        "model_weights": len(models),
        "plugin_files": len(plugin_files),
        "release_files": len(release_files),
        "overall_acceptance_passed": False,
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
