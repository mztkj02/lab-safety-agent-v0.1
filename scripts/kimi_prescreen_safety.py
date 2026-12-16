import base64
import csv
import json
import os
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests

ROOT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
KEY = os.environ["KIMI_CODE_API_KEY"]
URL = "https://api.kimi.com/coding/v1/chat/completions"
PROMPT = """你是实验室安全图像标注员。只根据可见证据判断，不猜测。
风险类型只能是：ppe_missing、flammable_near_heat、food_or_drink、reagent_management、spill_or_obstruction、packaging_damage、container_bulging、other。
- normal：没有明确风险
- risk：有明确风险，必须给risk_type和evidence
- abstain：关键对象不可见或无法判断
只输出JSON：{"label":"normal|risk|abstain","risk_type":"","evidence":""}。"""


def review(row):
    path = ROOT / row["file"]
    mime = "image/jpeg" if path.suffix.lower() in {".jpg", ".jpeg"} else "image/png"
    data_url = f"data:{mime};base64," + base64.b64encode(path.read_bytes()).decode("ascii")
    payload = {
        "model": "k3.1-pro",
        "messages": [
            {"role": "system", "content": PROMPT},
            {"role": "user", "content": [{"type": "image_url", "image_url": {"url": data_url}}, {"type": "text", "text": "请标注这张图。"}]},
        ],
        "reasoning_effort": "low",
        "max_tokens": 2000,
    }
    try:
        res = requests.post(URL, headers={"Authorization": f"Bearer {KEY}", "Content-Type": "application/json", "User-Agent": "DSH/0.3.0"}, json=payload, timeout=180)
        res.raise_for_status()
        body = res.json()
        content = body["choices"][0]["message"]["content"]
        answer = json.loads(content)
        error = ""
    except Exception as exc:
        answer = {}
        error = f"{type(exc).__name__}: {exc}"
    return {"index": row["index"], "file": row["file"], "answer": answer, "error": error}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--labels", type=Path, default=ROOT / "reports/safety_test/human_labels_template.csv")
    parser.add_argument("--out", type=Path, default=ROOT / "reports/safety_test/kimi_missing17_suggestions.json")
    args = parser.parse_args()
    rows = list(csv.DictReader(args.labels.open(encoding="utf-8-sig")))
    missing = [r for r in rows if not (r.get("human_label") or "").strip()]
    results = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(review, row) for row in missing]
        for future in as_completed(futures):
            results.append(future.result())
            print(len(results), len(missing), flush=True)
    results.sort(key=lambda r: int("".join(ch for ch in r["index"] if ch.isdigit())))
    out = args.out
    out.write_text(json.dumps({"results": results}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
