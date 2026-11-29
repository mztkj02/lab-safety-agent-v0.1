"""从 Wikimedia Commons 抓公开授权的实验室图片/视频，建「真实场景」外部测试池。

为什么要单独一个池子：现有 84 张里 49 张是合成图，真实照片只有 35 张，
误报率是在这 35 张上算的，样本太薄。这里抓的是真实实验室照片（多数是正常场景），
用来做两件事：
1. **误报压力测试**：正常实验室照片上不该报风险，这是最硬的负样本；
2. **弱标注召回池**：按关键词抓「洒漏 / 破碎玻璃 / 无护目镜」等，人工复核后再进标注。

诚实边界（必须写进报告）：
- 授权按 Commons 上的 LicenseShortName 过滤，只收 CC0 / 公有领域 / CC BY / CC BY-SA；
- 每张图的作者、授权、原始页面都写进 manifest，供署名；
- 关键词只给**弱标签**，不能当金标准；进评测前必须人工复核（本项目只复核了其中一部分）；
- 抓取不做任何「危险行为摆拍」，只用公开素材。

用法：
    python scripts/fetch_public_lab_images.py --per-query 30
    python scripts/fetch_public_lab_images.py --query "chemical spill" --per-query 10
"""

import argparse
import hashlib
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List

PROJECT_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = PROJECT_ROOT / "data" / "external"
MANIFEST = OUT_DIR / "manifest.jsonl"
API = "https://commons.wikimedia.org/w/api.php"
UA = "lab-safety-agent/0.1 (course project; contact: local)"

ALLOWED_LICENSES = ("cc0", "public domain", "cc by", "cc-by", "cc by-sa", "cc-by-sa", "pd")

#: 关键词 → 弱标签（只作提示，进评测前须人工复核）
QUERIES: Dict[str, str] = {
    "chemistry laboratory": "normal?",
    "laboratory bench glassware": "normal?",
    "fume hood laboratory": "normal?",
    "laboratory safety goggles": "normal?",
    "chemical spill laboratory": "spill_or_obstruction?",
    "broken glassware laboratory": "spill_or_obstruction?",
    "unlabeled chemical bottles": "reagent_management?",
    "food drink laboratory": "food_or_drink?",
    "bunsen burner flammable": "flammable_near_heat?",
    "laboratory without gloves": "ppe_missing?",
}


def _api(params: Dict[str, Any]) -> Dict[str, Any]:
    query = urllib.parse.urlencode({**params, "format": "json", "formatversion": "2"})
    req = urllib.request.Request(f"{API}?{query}", headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _license_ok(meta: Dict[str, Any]) -> bool:
    raw = ""
    try:
        raw = meta["LicenseShortName"]["value"].lower()
    except (KeyError, TypeError):
        return False
    return any(token in raw for token in ALLOWED_LICENSES)


CATEGORIES: Dict[str, str] = {
    "Category:Laboratory accidents": "hazard?",
    "Category:Chemical spills": "spill_or_obstruction?",
    "Category:Broken glassware": "spill_or_obstruction?",
    "Category:Laboratory safety": "normal?",
    "Category:Chemical laboratories": "normal?",
    "Category:Fume hoods": "normal?",
    "Category:Laboratory glassware": "normal?",
    "Category:Bunsen burners": "flammable_near_heat?",
}


def _category(title: str, limit: int) -> List[Dict[str, Any]]:
    data = _api({
        "action": "query",
        "generator": "categorymembers",
        "gcmtitle": title,
        "gcmtype": "file",
        "gcmlimit": str(min(limit, 50)),
        "prop": "imageinfo",
        "iiprop": "url|size|mime|extmetadata",
        "iiurlwidth": "1024",
    })
    return _filter((data.get("query") or {}).get("pages") or [])


def _filter(pages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out = []
    for page in pages:
        info = (page.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata") or {}
        mime = info.get("mime") or ""
        if mime not in ("image/jpeg", "image/png", "image/webp"):
            continue
        if int(info.get("width") or 0) < 800:
            continue
        if not _license_ok(meta):
            continue
        url = info.get("thumburl") or info.get("url")
        if not url:
            continue
        out.append({
            "title": page.get("title"),
            "page": info.get("descriptionurl") or "",
            "url": url,
            "width": info.get("width"),
            "height": info.get("height"),
            "license": (meta.get("LicenseShortName") or {}).get("value", ""),
            "author": (meta.get("Artist") or {}).get("value", "")[:120],
        })
    return out


def _search(query: str, limit: int) -> List[Dict[str, Any]]:
    data = _api({
        "action": "query",
        "generator": "search",
        "gsrsearch": f"filetype:bitmap {query}",
        "gsrnamespace": "6",
        "gsrlimit": str(min(limit, 50)),
        "prop": "imageinfo",
        "iiprop": "url|size|mime|extmetadata",
        "iiurlwidth": "1280",
    })
    pages = (data.get("query") or {}).get("pages") or []
    return _filter(pages)


def _download(url: str, dest: Path) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as resp:
        blob = resp.read()
    dest.write_bytes(blob)
    return hashlib.sha256(blob).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--per-query", type=int, default=30)
    parser.add_argument("--query", default="")
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    seen = set()
    if MANIFEST.exists():
        for line in MANIFEST.read_text(encoding="utf-8").splitlines():
            try:
                seen.add(json.loads(line)["sha256"])
            except Exception:  # noqa: BLE001
                continue

    queries = {args.query: "manual?"} if args.query else QUERIES
    cats = {} if args.query else CATEGORIES
    saved = skipped = failed = 0
    with MANIFEST.open("a", encoding="utf-8") as fh:
        plan = [(q, w, "search") for q, w in queries.items()] +                [(c, w, "category") for c, w in cats.items()]
        for query, weak, kind in plan:
            try:
                items = (_category(query, args.per_query) if kind == "category"
                         else _search(query, args.per_query))
            except Exception as err:  # noqa: BLE001
                print(f"[跳过] {query}: {err}")
                continue
            print(f"[{query}] 候选 {len(items)} 张")
            for item in items:
                name = hashlib.sha1(item["url"].encode()).hexdigest()[:10] + ".jpg"
                dest = OUT_DIR / name
                if dest.exists():
                    skipped += 1
                    continue
                sha = ""
                for attempt in range(3):
                    try:
                        sha = _download(item["url"], dest)
                        break
                    except Exception as err:  # noqa: BLE001
                        if "429" in str(err) and attempt < 2:
                            time.sleep(4 * (attempt + 1))
                            continue
                        failed += 1
                        print(f"  下载失败：{err}")
                        break
                if not sha:
                    continue
                time.sleep(1.2)
                if sha in seen:
                    dest.unlink(missing_ok=True)
                    skipped += 1
                    continue
                seen.add(sha)
                record = {**item, "sha256": sha, "file": dest.name,
                          "query": query, "weak_label": weak,
                          "fetched_at": time.strftime("%Y-%m-%d %H:%M:%S")}
                fh.write(json.dumps(record, ensure_ascii=False) + "\n")
                saved += 1
            time.sleep(1.0)
    print(f"\n完成：新增 {saved} 张，跳过 {skipped}，失败 {failed}")
    print(f"清单：{MANIFEST}")
    print("提醒：weak_label 只是关键词猜测，进评测前必须人工复核。")


if __name__ == "__main__":
    main()
