"""对比两版护目镜提问：v1 只问"护目镜/防护眼镜"，v2 把防护面屏、清洁服透明面窗也算上。

用例：dev 上被判"没戴"的 4 张正常图 + test 的 5 张 ppe_missing + 3 张正常图。
"""

import json
import sys
from pathlib import Path

PROJECT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
sys.path.insert(0, str(PROJECT / "src"))

from llm import get_llm  # noqa: E402
from PIL import Image  # noqa: E402

V1 = ("这是一张实验室人物头部的放大裁剪图。只回答一个问题：此人是否佩戴护目镜或防护眼镜"
      "（goggles / safety glasses）？普通近视眼镜不算。\n"
      '只输出 JSON：{"goggles": true/false, "reason": "依据"}')

V2 = ("这是一张实验室人物头部的放大裁剪图。回答一个问题：此人眼部是否有任何形式的防护？"
      "护目镜、安全眼镜、防护面屏、连体防护服的透明面窗都算；口罩、发帽不算；"
      "普通近视眼镜不算。\n"
      '只输出 JSON：{"protected": true/false, "what": "看到的防护类型", "reason": "依据"}')

CASES = [
    ("dev_fp", PROJECT / "data" / "web_raw" / "12285817.jpg"),
    ("dev_fp", PROJECT / "data" / "web_raw" / "15831822.jpg"),
    ("dev_fp", PROJECT / "data" / "web_raw" / "3735711.jpg"),
    ("dev_fp", PROJECT / "data" / "web_raw" / "9574397.jpg"),
    ("ppe_missing", PROJECT / "data" / "web_raw" / "8851786.jpg"),
    ("ppe_missing", PROJECT / "data" / "synth" / "synth_ppe_missing_02.jpg"),
    ("ppe_missing", PROJECT / "data" / "synth" / "synth_ppe_missing_03.jpg"),
    ("ppe_missing", PROJECT / "data" / "synth" / "synth_ppe_missing_05.jpg"),
    ("ppe_missing", PROJECT / "data" / "synth" / "synth_ppe_missing_06.jpg"),
    ("normal_goggles", PROJECT / "data" / "web_raw" / "4031319.jpg"),
    ("normal_goggles", PROJECT / "data" / "web_raw" / "4031524.jpg"),
    ("normal_goggles", PROJECT / "data" / "web_raw" / "9243372.jpg"),
]


def main() -> None:
    from ultralytics import YOLO

    detector = YOLO(r"D:\XHHinfo\relate-sandbox\weights\yolo26m.pt")
    llm = get_llm()
    out = []
    for tag, path in CASES:
        if not path.exists():
            print("缺图", path)
            continue
        image = Image.open(path).convert("RGB")
        det = detector(image, conf=0.3, verbose=False, classes=[0])[0]
        heads = []
        for box in det.boxes:
            x1, y1, x2, y2 = [float(v) for v in box.xyxy[0]]
            h = y2 - y1
            crop = image.crop((int(max(0, x1)), int(max(0, y1)), int(min(image.width, x2)),
                               int(min(image.height, y1 + 0.45 * h))))
            if crop.width >= 60:
                heads.append(crop.resize((crop.width * 2, crop.height * 2)))
        if not heads:
            print(tag, path.name, "没检到人")
            continue
        crop_path = Path(r"D:\XHHinfo\tmp\head_ppe_v2") / f"{path.stem}.jpg"
        crop_path.parent.mkdir(parents=True, exist_ok=True)
        heads[0].save(crop_path, quality=92)
        a1 = llm.analyze_images(V1, [crop_path], task="ppe_v1")
        a2 = llm.analyze_images(V2, [crop_path], task="ppe_v2")
        row = {"tag": tag, "image": path.name,
               "v1_goggles": a1.get("goggles") if isinstance(a1, dict) else None,
               "v2_protected": a2.get("protected") if isinstance(a2, dict) else None,
               "v2_what": a2.get("what") if isinstance(a2, dict) else None}
        out.append(row)
        print(json.dumps(row, ensure_ascii=False))

    Path(r"D:\XHHinfo\tmp\prompt_ab.json").write_text(json.dumps(out, ensure_ascii=False, indent=2),
                                                     encoding="utf-8")


if __name__ == "__main__":
    main()
