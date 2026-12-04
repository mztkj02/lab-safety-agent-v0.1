"""按「normal 必须是防护齐全」的口径生成 v2 标注，并列出被改的样本供人工确认。

规则：真值 normal，但头部复核判定「有人没戴护目镜」的样本 → 改成 ppe_missing。
输出：data/web_labels_{dev,test}_v2.csv，以及改判清单。
"""

import csv
import json
import sys
from pathlib import Path

PROJECT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")


def rewrite(csv_path: Path, zoom_path: Path, out_path: Path) -> list[dict]:
    rows = list(csv.DictReader(csv_path.open(encoding="utf-8-sig")))
    zoom = json.loads(zoom_path.read_text(encoding="utf-8")) if zoom_path.exists() else {}
    fields = list(rows[0].keys())
    if "note" not in fields:
        fields.append("note")
    changed = []
    for row in rows:
        key = row["sample_id"].replace("web_", "")
        verdict = zoom.get(row["sample_id"]) or zoom.get(key) or {}
        if row["risk_type"] == "normal" and verdict.get("any_without_goggles"):
            row["risk_type"] = "ppe_missing"
            row["note"] = "v2: 有人员未佩戴护目镜，按防护齐全口径改判"
            changed.append({"sample_id": row["sample_id"], "file": row["file_path"]})
    with out_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    return changed


def main() -> None:
    dev = rewrite(PROJECT / "data" / "web_labels_dev.csv",
                  Path(r"D:\XHHinfo\tmp\ppe_zoom_dev\verdicts.json"),
                  PROJECT / "data" / "web_labels_dev_v2.csv")
    test = rewrite(PROJECT / "data" / "web_labels_test.csv",
                   Path(r"D:\XHHinfo\tmp\ppe_zoom\verdicts.json"),
                   PROJECT / "data" / "web_labels_test_v2.csv")
    print("dev 改判", len(dev))
    for row in dev:
        print("  ", row)
    print("test 改判", len(test))
    for row in test:
        print("  ", row)


if __name__ == "__main__":
    main()
