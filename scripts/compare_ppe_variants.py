"""对比：基线 vs 加「头部裁剪护目镜」 vs 完美 PPE（上限）三种口径。

用法：python scripts/compare_ppe_variants.py
读取：D:\\XHHinfo\\tmp\\test-baseline2\\multi/*.json（基线报告）
      D:\\XHHinfo\\tmp\\ppe_zoom\\verdicts.json（头部裁剪判定）
输出：reports/experiments/ppe_zoom_comparison.md/json
"""

import csv
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from evaluate import evaluate_run, load_costs, load_labels, load_predictions  # noqa: E402

BASE_DIR = PROJECT_ROOT.parent.parent / "tmp" / "test-baseline2" / "multi"
VERDICTS = PROJECT_ROOT.parent.parent / "tmp" / "ppe_zoom" / "verdicts.json"
OUT_DIR = PROJECT_ROOT / "reports" / "experiments" / "ppe_zoom"


def clone_with_ppe(dst: Path, verdicts: dict, mode: str) -> None:
    """复制基线报告，按 mode 注入 ppe_missing。

    mode = "zoom"：头部裁剪判定「有人没戴护目镜」就注入；
    mode = "oracle"：只在真值是 ppe_missing 的样本上注入（完美检测器上限）。
    """
    dst.mkdir(parents=True, exist_ok=True)
    for path in BASE_DIR.glob("*_report.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        sample = data["sample_id"]
        verdict = verdicts.get(sample) or verdicts.get("web_" + sample) or {}
        truth = verdict.get("truth")
        should_add = False
        if mode == "zoom":
            should_add = bool(verdict.get("any_without_goggles"))
        elif mode == "oracle":
            should_add = truth == "ppe_missing"
        if should_add and not any(f.get("risk_type") == "ppe_missing" for f in data.get("findings", [])):
            data.setdefault("findings", []).append({
                "risk_type": "ppe_missing", "severity": "medium", "confidence": 0.9,
                "evidence": "头部裁剪放大后判定：此人未佩戴护目镜",
                "location": "人物头部", "status": "confirmed",
                "source_image": data.get("source_image", ""),
            })
        (dst / path.name).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def summarize(name: str, reports_dir: Path, labels) -> dict:
    metrics = evaluate_run(labels, load_predictions(reports_dir), load_costs(BASE_DIR))
    per_class = {c["risk_type"]: {"p": round(c["precision"], 3), "r": round(c["recall"], 3),
                                  "f1": round(c["f1"], 3)} for c in metrics["per_class"]}
    return {
        "name": name,
        "macro_f1": round(metrics["macro"]["f1"], 3),
        "macro_p": round(metrics["macro"]["precision"], 3),
        "macro_r": round(metrics["macro"]["recall"], 3),
        "fpr": round(metrics["false_positive_rate"], 3),
        "fpr_on_normal": round(metrics["false_positive_rate_on_normal"], 3),
        "miss": round(metrics["miss_rate"], 3),
        "per_class": per_class,
    }


def main() -> None:
    labels = load_labels(PROJECT_ROOT / "data" / "web_labels_test.csv")
    verdicts = json.loads(VERDICTS.read_text(encoding="utf-8"))
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    variants = {}
    variants["baseline"] = summarize("基线（无护目镜增强）", BASE_DIR, labels)
    for mode, label in (("zoom", "头部裁剪（真实判定）"), ("oracle", "完美 PPE（理论上限）")):
        dst = OUT_DIR / f"_reports_{mode}"
        clone_with_ppe(dst, verdicts, mode)
        variants[mode] = summarize(label, dst, labels)

    lines = ["# 护目镜增强对比：基线 / 头部裁剪 / 理论上限", "",
             "| 口径 | Macro F1 | Macro P | Macro R | 误报样本率 | 正常图误报率 | 漏报率 |",
             "| --- | --- | --- | --- | --- | --- | --- |"]
    for key in ("baseline", "zoom", "oracle"):
        v = variants[key]
        lines.append(f"| {v['name']} | {v['macro_f1']} | {v['macro_p']} | {v['macro_r']} | "
                     f"{v['fpr']} | {v['fpr_on_normal']} | {v['miss']} |")
    lines += ["", "## 分类别（F1）", "", "| 风险类型 | 基线 | 头部裁剪 | 完美 PPE |", "| --- | --- | --- | --- |"]
    for cls in variants["baseline"]["per_class"]:
        lines.append(f"| {cls} | {variants['baseline']['per_class'][cls]['f1']} | "
                     f"{variants['zoom']['per_class'][cls]['f1']} | {variants['oracle']['per_class'][cls]['f1']} |")

    (OUT_DIR / "comparison.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (OUT_DIR / "comparison.json").write_text(json.dumps(variants, ensure_ascii=False, indent=2),
                                             encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
