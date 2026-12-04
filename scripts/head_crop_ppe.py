"""实验：把人物头部裁出来放大再问一次，看能不能救回护目镜判断。

背景：整图问「有没有戴护目镜」时，模型 5/5 全漏——护目镜在整图里只有几十像素。
做法：YOLO 检人 -> 取头部区域（上 1/3）-> 放大 2 倍 -> 单独问模型「戴没戴护目镜」。

用法：python scripts/head_crop_ppe.py
"""

import csv
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from llm import get_llm  # noqa: E402

SAND = Path(r"D:\XHHinfo\relate-sandbox")
OUT = Path(r"D:\XHHinfo\tmp\head_ppe")
OUT.mkdir(parents=True, exist_ok=True)

PROMPT = (
    "这是一张实验室里人物头部的放大裁剪图。请只回答一个问题："
    "这个人是否佩戴了护目镜或防护眼镜（goggles / safety glasses）？"
    "普通近视眼镜不算护目镜。\n"
    "只输出 JSON：{\"goggles\": true/false, \"reason\": \"看到的依据\"}"
)


def head_crops(image_path: Path, detector):
    from PIL import Image

    image = Image.open(image_path).convert("RGB")
    result = detector(image, conf=0.3, verbose=False)[0]
    crops = []
    for box in result.boxes:
        if result.names[int(box.cls)] != "person":
            continue
        x1, y1, x2, y2 = [float(v) for v in box.xyxy[0]]
        h = y2 - y1
        head = image.crop((int(max(0, x1 - 0.05 * (x2 - x1))), int(max(0, y1 - 0.05 * h)),
                           int(min(image.width, x2 + 0.05 * (x2 - x1))), int(min(image.height, y1 + 0.45 * h))))
        if head.width < 60:
            continue
        head = head.resize((head.width * 2, head.height * 2))
        crops.append(head)
    return image, crops


def main() -> None:
    from ultralytics import YOLO

    detector = YOLO(str(SAND / "weights" / "yolo26m.pt"))
    llm = get_llm()

    rows = list(csv.DictReader((PROJECT_ROOT / "data" / "web_labels_test.csv").open(encoding="utf-8-sig")))
    targets = [r for r in rows if r["risk_type"] == "ppe_missing" or r["risk_type"] == "normal"]
    hits = 0
    total = 0
    results = []
    for row in targets:
        path = PROJECT_ROOT / row["file_path"]
        if not path.exists():
            continue
        image, crops = head_crops(path, detector)
        if not crops:
            results.append({"sample": row["sample_id"], "truth": row["risk_type"], "note": "没检到人物"})
            continue
        head_path = OUT / f"{row['sample_id']}_head.jpg"
        crops[0].save(head_path, quality=92)
        try:
            answer = llm.analyze_images(PROMPT, [head_path], task="head_ppe")
        except Exception as err:  # noqa: BLE001
            results.append({"sample": row["sample_id"], "truth": row["risk_type"], "error": str(err)[:80]})
            continue
        goggles = bool(answer.get("goggles")) if isinstance(answer, dict) else None
        expected_goggles = row["risk_type"] == "normal"
        verdict = "OK" if goggles == expected_goggles else "WRONG"
        if verdict == "OK":
            hits += 1
        total += 1
        results.append({"sample": row["sample_id"], "truth": row["risk_type"],
                        "goggles": goggles, "verdict": verdict,
                        "reason": str(answer.get("reason"))[:80] if isinstance(answer, dict) else ""})
        print(row["sample_id"], row["risk_type"], "goggles=", goggles, verdict)

    print(f"\n头部裁剪判定：{hits}/{total} 与标签一致")
    (OUT / "results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
