"""给外部抓取图做初筛标注（normal / hazard? / irrelevant / pending）。

规则（保守）：
- 来自「正常场景」分类或关键词的 → normal；
- 来自事故/洒漏/破碎/饮食/无手套等关键词的 → hazard?（弱标注，需人工复核）；
- 标题明显不是实验室（花卉、油画、航天、食品加工等）→ irrelevant，不进训练也不进评测；
- 其余 → pending。

输出 data/external_labels.csv，供训练脚本与误报测试使用。
"""

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "data" / "external" / "manifest.jsonl"
OUT = ROOT / "data" / "external_labels.csv"

NORMAL_QUERIES = {
    "chemistry laboratory", "laboratory bench glassware", "fume hood laboratory",
    "laboratory safety goggles", "Category:Laboratories",
    "Category:Chemistry laboratories", "Category:Fume hoods",
    "Category:Laboratory glassware", "Category:Laboratory equipment",
    "Category:Bunsen burners", "Category:Microbiology laboratories",
    "Category:Physics laboratories", "Category:Laboratory safety",
}
HAZARD_QUERIES = {
    "chemical spill laboratory", "broken glassware laboratory", "unlabeled chemical bottles",
    "food drink laboratory", "bunsen burner flammable", "laboratory without gloves",
    "Category:Industrial accidents", "Category:Explosions",
}
NOT_LAB = (
    "flower", "daisy", "gold", "painting", "astronaut", "oyster", "journal", "blaze",
    "picasso", "decompression", "pacemaker", "food safety", "usda", "navy", "flickr",
    "portrait", "map", "diagram", "logo", "poster", "book", "stamp", "coin",
)


def main() -> None:
    rows = [json.loads(line) for line in MANIFEST.read_text(encoding="utf-8").splitlines() if line.strip()]
    out = []
    for item in rows:
        title = (item.get("title") or "").lower()
        query = item.get("query", "")
        if any(tok in title for tok in NOT_LAB):
            label, note = "irrelevant", "标题显示不是实验室场景，剔除"
        elif query in NORMAL_QUERIES:
            label, note = "normal", "普通实验室场景（分类/关键词筛出，抽查确认）"
        elif query in HAZARD_QUERIES:
            label, note = "hazard?", "事故/异常关键词（弱标注，需人工看图确认）"
        else:
            label, note = "pending", "需人工看图确认"
        out.append({
            "file": item["file"], "title": item.get("title", ""), "label": label,
            "weak_label": item.get("weak_label", ""), "query": query,
            "note": note, "license": item.get("license", ""), "page": item.get("page", ""),
        })
    with OUT.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(out[0].keys()))
        writer.writeheader()
        writer.writerows(out)

    from collections import Counter

    print("总图数", len(out))
    print(Counter(item["label"] for item in out))
    print(Counter(item["query"] for item in out if item["label"] == "normal").most_common())


if __name__ == "__main__":
    main()
