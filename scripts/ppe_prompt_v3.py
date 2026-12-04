"""第三版护目镜提问：先判断脸部是否看得清，再看有没有眼部防护。

动机：dev 上 4 张误报里有几张人物是侧脸/背对/被防护服遮住，
模型"看不到防护"就被当成"没戴"，其实是"看不见脸"。
新增 face_visible 字段，只有 face_visible=true 且 protected=false 才算 PPE 缺失。
"""

import json
import sys
from pathlib import Path

PROJECT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
sys.path.insert(0, str(PROJECT / "src"))

from llm import get_llm  # noqa: E402
from PIL import Image  # noqa: E402

V3 = ("这是一张实验室人物头部的放大裁剪图。先判断能不能看清这个人的眼睛/面部，"
      "再看眼部有没有防护。护目镜、安全眼镜、防护面屏、连体防护服的透明面窗都算防护；"
      "口罩、发帽、背影、被遮挡都算看不清面部。\n"
      '只输出 JSON：{"face_visible": true/false, "protected": true/false, '
      '"reason": "依据"}')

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
            continue
        image = Image.open(path).convert("RGB")
        det = detector(image, conf=0.3, verbose=False, classes=[0])[0]
        heads = []
        for box in det.boxes:
            x1, y1, x2, y2 = [float(v) for v in box.xyxy[0]]
            h = y2 - y1
            crop = image.crop((int(max(0, x1)), int(max(0, y1)),
                               int(min(image.width, x2)), int(min(image.height, y1 + 0.45 * h))))
            if crop.width >= 60:
                heads.append(crop.resize((crop.width * 2, crop.height * 2)))
        if not heads:
            continue
        crop_path = Path(r"D:\XHHinfo\tmp\head_ppe_v3") / f"{path.stem}.jpg"
        crop_path.parent.mkdir(parents=True, exist_ok=True)
        heads[0].save(crop_path, quality=92)
        answer = llm.analyze_images(V3, [crop_path], task="ppe_v3")
        row = {"tag": tag, "image": path.name,
               "face_visible": answer.get("face_visible") if isinstance(answer, dict) else None,
               "protected": answer.get("protected") if isinstance(answer, dict) else None,
               "reason": (answer.get("reason") or "")[:40] if isinstance(answer, dict) else ""}
        out.append(row)
        print(json.dumps(row, ensure_ascii=False))

    Path(r"D:\XHHinfo\tmp\prompt_v3.json").write_text(json.dumps(out, ensure_ascii=False, indent=2),
                                                    encoding="utf-8")


if __name__ == "__main__":
    main()
