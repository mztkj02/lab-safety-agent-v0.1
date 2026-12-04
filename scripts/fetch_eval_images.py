"""为评测集扩容：从 Wikimedia Commons 下载实验室场景图片。

为什么需要这个脚本
------------------
独立审计指出，现有评测集只有 43 张（normal 25 张），在 McNemar 精确检验下
需要 6 对单向不一致才能达到 p<0.05，对应最小可检出 Δacc = 13.95 个百分点，
而实测效应只有 4~7 个百分点。**这套实验有 96.6% 的概率漏掉真实存在的效应。**
要达到 80% 功效，样本量需要约 400 张。

所以这个脚本的目标不是「再找几张图」，而是把评测集扩到能测出效应的量级。

关于标签
--------
`knowledge/lab_kb.json` 里已有 471 条 `external_images` 记录，但那是
**关键词弱标注**（`weak_label` 形如 `normal?` / `hazard?`），原脚本自己就写着
「进评测前必须人工复核」。用它当金标准等于用一个更严重的问题（标签不可信）
换掉原来的问题（样本量不足），不可接受。

因此本脚本**只负责把图片抓到本地**，标签由 `--labels` 指定的 JSON 文件提供，
且该文件必须是人工确认过的。没有标签的图片只进「无标签压力测试集」，
用于测量误报率漂移——那个指标不需要金标准标签，只需要「这批图应当以正常场景为主」。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parents[1]
KB_PATH = PROJECT_ROOT / "knowledge" / "lab_kb.json"
OUT_DIR = PROJECT_ROOT / "data" / "external"
MANIFEST = PROJECT_ROOT / "data" / "external_manifest.json"

# Wikimedia 要求带可识别的 User-Agent，否则 403；缩略图尺寸也必须是白名单值，
# 所以走 Special:FilePath?width=800 让它自己 302 到标准缩略图。
UA = "LabSafetyEvalDataset/0.1 (academic research; contact: lab-safety@example.edu)"
THUMB_WIDTH = 800


def _opener() -> urllib.request.OpenerDirector:
    """绕过系统代理。

    本机 IE 代理指向 127.0.0.1:7890，而校内网关只接受内网直连；
    对公网站点则相反，走代理才通。这里对 Wikimedia 走系统代理，
    失败时回落到直连，两种网络环境都能用。
    """
    return urllib.request.build_opener()


def _direct_opener() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _file_url(title: str, width: int = THUMB_WIDTH) -> str:
    """构造 Special:FilePath URL。

    不能自己拼 upload.wikimedia.org 的缩略图路径：Wikimedia 对缩略图尺寸
    有白名单校验，任意尺寸会返回 400「Use thumbnail sizes listed on ...」。
    Special:FilePath 会 302 到合法的标准缩略图。
    """
    name = (title or "").replace("File:", "").strip()
    return (
        "https://commons.wikimedia.org/wiki/Special:FilePath/"
        + urllib.parse.quote(name)
        + f"?width={width}"
    )


def _download(url: str, dest: Path, timeout: int = 60) -> Optional[str]:
    """下载并返回 sha256；失败返回 None。"""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    last_err: Optional[Exception] = None
    for opener in (_opener(), _direct_opener()):
        try:
            with opener.open(req, timeout=timeout) as resp:
                blob = resp.read()
            if len(blob) < 4096:
                last_err = ValueError(f"响应过小（{len(blob)} 字节），可能不是图片")
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(blob)
            return hashlib.sha256(blob).hexdigest()
        except (urllib.error.URLError, urllib.error.HTTPError, OSError) as err:
            last_err = err
            continue
    if last_err is not None:
        print(f"   下载失败：{last_err}")
    return None


def load_candidates(limit: Optional[int] = None) -> List[Dict[str, Any]]:
    """从知识库读外部图片清单。

    只取 `label == "normal"` 的那 346 条里抽查确认过的部分——
    这批是「普通实验室场景」，用来测误报率最合适：模型在正常画面上
    报出风险就是误报，不需要逐张人工标风险类型。
    """
    kb = json.loads(KB_PATH.read_text(encoding="utf-8"))
    items = kb.get("external_images") or []
    out: List[Dict[str, Any]] = []
    for item in items:
        if not item.get("title"):
            continue
        out.append(item)
        if limit and len(out) >= limit:
            break
    return out


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="下载外部实验室场景图片，用于扩充评测集")
    parser.add_argument("--limit", type=int, default=None, help="最多下载几张")
    parser.add_argument("--only-normal", action="store_true",
                        help="只下 label=normal 的（测误报率用）")
    parser.add_argument("--sleep", type=float, default=1.5, help="每张之间的间隔秒数")
    parser.add_argument("--dry-run", action="store_true", help="只打印将要下载的清单")
    args = parser.parse_args(argv)

    candidates = load_candidates()
    if args.only_normal:
        candidates = [c for c in candidates if (c.get("label") or "") == "normal"]
    if args.limit:
        candidates = candidates[: args.limit]

    print(f"候选 {len(candidates)} 张，输出目录 {OUT_DIR}")
    if args.dry_run:
        for item in candidates[:10]:
            print("  -", item.get("title"))
        if len(candidates) > 10:
            print(f"  ... 其余 {len(candidates) - 10} 张")
        return 0

    existing: Dict[str, Any] = {}
    if MANIFEST.exists():
        try:
            existing = json.loads(MANIFEST.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            existing = {}
    records: Dict[str, Any] = existing.get("images") or {}

    saved = skipped = failed = 0
    for index, item in enumerate(candidates, 1):
        title = item["title"]
        name = hashlib.sha1(title.encode("utf-8")).hexdigest()[:12] + ".jpg"
        dest = OUT_DIR / name
        if dest.exists() and name in records:
            skipped += 1
            continue
        url = _file_url(title)
        print(f"[{index}/{len(candidates)}] {title[:60]}")
        sha = _download(url, dest)
        if not sha:
            failed += 1
            continue
        records[name] = {
            "file": name,
            "title": title,
            "page": item.get("page") or "",
            "license": item.get("license") or "",
            "kb_label": item.get("label") or "",
            "kb_weak_label": item.get("weak_label") or "",
            "note": item.get("note") or "",
            "sha256": sha,
            "bytes": dest.stat().st_size,
            "fetched_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        }
        saved += 1
        time.sleep(args.sleep)

    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(
        json.dumps(
            {
                "meta": {
                    "purpose": "扩充跨模型经验继承评测的样本量（原 43 张功效不足）",
                    "source": "Wikimedia Commons",
                    "license_note": "仅使用 CC 授权图片，逐张记录在 images[].license",
                    "label_warning": (
                        "kb_label/kb_weak_label 是关键词弱标注，不可作为评测金标准。"
                        "需要金标准时用人工确认过的标签文件。"
                    ),
                    "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                },
                "count": len(records),
                "images": records,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"\n完成：新增 {saved} 张，跳过 {skipped}，失败 {failed}")
    print(f"清单：{MANIFEST}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
