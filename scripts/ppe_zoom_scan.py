"""对测试集每张图做「头部裁剪 → 是否戴护目镜」判定，输出 JSON 供合并。

用沙箱 venv 跑（需要 ultralytics + 主项目的 llm 模块）：
  D:\\XHHinfo\\relate-sandbox\\.venv\\Scripts\\python.exe scripts/ppe_zoom_scan.py
"""

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from llm import get_llm  # noqa: E402

WEIGHTS = Path(r"D:\XHHinfo\relate-sandbox\weights\yolo26m.pt")
OUT_DIR = Path(r"D:\XHHinfo\tmp\ppe_zoom")
OUT_DIR.mkdir(parents=True, exist_ok=True)

PROMPT = (
    "这是一张实验室人物头部的放大裁剪图。只回答一个问题："
    "此人是否佩戴护目镜或防护眼镜（goggles / safety glasses）？普通近视眼镜不算。\n"
    "只输出 JSON：{\"goggles\": true/false, \"reason\": \"依据\"}"
)


def main() -> None:
    from PIL import Image
    from ultralytics import YOLO

    import csv

    detector = YOLO(str(WEIGHTS))
    llm = get_llm()
    rows = list(csv.DictReader((PROJECT_ROOT / "data" / "web_labels_test.csv").open(encoding="utf-8-sig")))

    results = {}
    for row in rows:
        image_path = PROJECT_ROOT / row["file_path"]
        if not image_path.exists():
            continue
        image = Image.open(image_path).convert("RGB")
        det = detector(image, conf=0.3, verbose=False)[0]
        people = []
        for box in det.boxes:
            if det.names[int(box.cls)] != "person":
                continue
            x1, y1, x2, y2 = [float(v) for v in box.xyxy[0]]
            h = y2 - y1
            head = image.crop((int(max(0, x1 - 0.05 * (x2 - x1))), int(max(0, y1 - 0.05 * h)),
                               int(min(image.width, x2 + 0.05 * (x2 - x1))),
                               int(min(image.height, y1 + 0.45 * h))))
            if head.width < 60:
                continue
            head = head.resize((head.width * 2, head.height * 2))
            crop_path = OUT_DIR / f"{row['sample_id']}_p{len(people)}.jpg"
            head.save(crop_path, quality=92)
            try:
                answer = llm.analyze_images(PROMPT, [crop_path], task="ppe_zoom")
                goggles = bool(answer.get("goggles")) if isinstance(answer, dict) else None
            except Exception as err:  # noqa: BLE001
                goggles = None
                print(f"{row['sample_id']} 调用失败：{str(err)[:60]}")
            people.append({"goggles": goggles, "crop": str(crop_path)})

        results[row["sample_id"]] = {
            "truth": row["risk_type"],
            "people": len(people),
            "any_without_goggles": any(p["goggles"] is False for p in people),
            "detail": people,
        }
        print(f"{row['sample_id']}: 人物 {len(people)}，"
              f"有人没戴护目镜={results[row['sample_id']]['any_without_goggles']}")

    (OUT_DIR / "verdicts.json").write_text(json.dumps(results, ensure_ascii=False, indent=2),
                                          encoding="utf-8")
    print("写入", OUT_DIR / "verdicts.json")


if __name__ == "__main__":
    main()
