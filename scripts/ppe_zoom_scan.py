"""批量跑头部复核（直接复用 src/ppe_zoom.py，保证和流水线同一套判定）。

用法：
  python scripts/ppe_zoom_scan.py --labels data/web_labels_dev.csv --out D:/tmp/ppe_zoom_dev
"""

import argparse
import csv
import json
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "src"))

from llm import get_llm  # noqa: E402
from ppe_zoom import scan_image  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--labels", default="data/web_labels_test.csv")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    llm = get_llm()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader((PROJECT / args.labels).open(encoding="utf-8-sig")))

    results = {}
    for row in rows:
        image_path = PROJECT / row["file_path"]
        if not image_path.exists():
            continue
        verdict = scan_image(llm, image_path, work_dir=out_dir)
        results[row["sample_id"]] = {
            "truth": row["risk_type"],
            "people": verdict.get("people", 0),
            "any_without_goggles": bool(verdict.get("any_without_goggles")),
            "status": verdict.get("status"),
        }
        print(f"{row['sample_id']}: 人物 {results[row['sample_id']]['people']}，"
              f"缺护目镜={results[row['sample_id']]['any_without_goggles']}")

    (out_dir / "verdicts.json").write_text(json.dumps(results, ensure_ascii=False, indent=2),
                                          encoding="utf-8")
    print("写入", out_dir / "verdicts.json")


if __name__ == "__main__":
    main()
