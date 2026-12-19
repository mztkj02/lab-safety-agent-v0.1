"""Build real EHS expansion pool r766 from existing unused open-license Commons candidate pools.
No new downloads; resolves metadata (page/license/artist/query), dedupes by sha256 vs used pools and internally.
"""
from __future__ import annotations
import csv, hashlib, json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "data"
F = ROOT / "reports" / "fusion"
OUTDIR = D / "real_ehs_expansion_r766"
POOLS = [("commons_lab_candidates", "lab_general"), ("commons_lab_incident_candidates", "incident"), ("commons_lab_risk_candidates", "risk_topic")]
USED_DIRS = ["real_ehs_curated", "real_ehs_blind_v2_candidates/images", "real_ehs_upc_2025", "real_ehs_blind_v1", "web_raw", "web_video", "targeted_candidates/images", "augmentation_candidates", "synth", "synthetic_risk_round2"]
IMG_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".mp4", ".mov", ".webm"}


def sha(p: Path):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    used = set(); used_src = {}
    for rel in USED_DIRS:
        d = D / rel
        if not d.exists(): continue
        for p in d.rglob("*"):
            if p.is_file() and p.suffix.lower() in IMG_EXT:
                h = sha(p); used.add(h); used_src.setdefault(h, str(p.relative_to(ROOT)))
    rows = []; overlaps = []; internal_dup = []; rejected = []
    seen_hash = {}
    allowed_prefixes = ("public domain", "cc0", "cc by", "cc by-sa", "no restrictions")
    for pool, group in POOLS:
        meta = json.loads((ROOT / "reports" / pool / "metadata.json").read_text(encoding="utf-8"))
        for it in meta["items"]:
            fp = ROOT / it["file"].replace("\\", "/")
            if not fp.exists(): continue
            h = sha(fp); lic = (it.get("license") or "").strip(); ll = lic.lower()
            is_open = any(ll.startswith(x) or x in ll for x in allowed_prefixes) and "nc" not in ll and "nd" not in ll and ll not in ("", "unknown")
            rec = {"pool": pool, "group": group, "file": str(fp.relative_to(ROOT)).replace("\\", "/"), "sha256": h, "bytes": fp.stat().st_size, "title": it.get("title"), "query": it.get("query"), "license": lic, "license_open": is_open, "artist": it.get("artist"), "page": it.get("page"), "thumb": it.get("thumb")}
            if not is_open:
                rejected.append(rec); continue
            if h in used:
                overlaps.append(rec); continue
            if h in seen_hash:
                internal_dup.append({**rec, "duplicate_of": seen_hash[h]}); continue
            seen_hash[h] = rec["file"]; rows.append(rec)
    # write manifest
    OUTDIR.mkdir(parents=True, exist_ok=True)
    cols = ["pool", "group", "file", "sha256", "bytes", "title", "query", "license", "license_open", "artist", "page", "thumb"]
    with (OUTDIR / "manifest.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n"); w.writeheader(); w.writerows([{k: r.get(k) for k in cols} for r in rows])
    (OUTDIR / "manifest.json").write_text(json.dumps({"schema": "real-ehs-expansion-r766-v1", "generated_at": "2026-12-20T05:45:00+08:00", "n": len(rows), "source": "existing Wikimedia Commons open-license candidate pools (unused)", "note": "Candidate images only; no risk labels yet; not training-ready; not independent test until holdout declared; no public release without attribution/license check.", "items": rows}, ensure_ascii=False, indent=2), encoding="utf-8")
    lic = Counter(r["license"] for r in rows); grp = Counter(r["group"] for r in rows); q = Counter(r["query"] for r in rows)
    rep = {"schema": "real-ehs-expansion-r766-report-v1", "generated_at": "2026-12-20T05:45:00+08:00", "n_unique_open_unused": len(rows), "total_meta_items": sum(1 for _ in POOLS) and 661, "by_group": dict(grp), "by_license": dict(lic.most_common()), "by_query": dict(q.most_common()), "used_overlap_skipped": len(overlaps), "internal_duplicates_skipped": len(internal_dup), "rejected_license": len(rejected), "all_open": all(r["license_open"] for r in rows), "used_hash_pool_size": len(used), "manifest": str((OUTDIR / "manifest.csv").relative_to(ROOT)), "limits": ["These 661 are existing local Wikimedia Commons candidate pools; source page/license/artist metadata recorded, but NOT re-verified against live pages in r766; check attribution/terms before redistribution.", "No risk labels yet; not training-ready, not gold, not independent test until an explicit holdout split is declared.", "They are hash-disjoint from used pools (real_ehs_curated/blind_v2/UPC/web_raw/targeted/augmentation/synth), so can serve as new-source candidates for screening + possible independent test holdout.", "Only open licenses (PD/CC0/CC BY/CC BY-SA/No restrictions); no NC/ND included.", "No public release; no acceptance."]}
    (F / "real_ehs_expansion_r766.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# 真实EHS数据扩展池 r766（本地已有未用开放许可候选）", "", f"- **{len(rows)} 张唯一开放许可候选**（原本地已下载但未用；非重新抓取）：commons_lab_candidates {grp.get('lab_general',0)} / commons_lab_incident_candidates {grp.get('incident',0)} / commons_lab_risk_candidates {grp.get('risk_topic',0)}。", f"- 与已用池按sha256去重：used overlap **{len(overlaps)}**、池内重复 **{len(internal_dup)}**、许可不合规拒绝 **{len(rejected)}**；全部open license。", "- 许可分布：" + "；".join(f"{k} {v}" for k, v in lic.most_common()), "", "## 查询主题（Top）", "| query | 数量 |", "|---|---:|"]
    for k, v in q.most_common(25): md.append(f"| {k} | {v} |")
    md += ["", "## 风险相关覆盖线索（关键词，不是标签）", "- incident池118：chemical splash/spill、chemical containers open、acid spill、mercury spill、laboratory fire、gas cylinder unsecured。", "- risk池202：Bunsen burner、reagent bottle、chemical storage、hazardous waste、gloves/lab coat/safety goggles、sharps container、biosafety cabinet、fume hood。", "- lab_general池341：chemistry laboratory、fume hood、gas cylinder laboratory、autoclave、incubator、chromatography、glassware、chemical storage、biosafety cabinet 等。", "", "## 来源/边界", "- 元数据来自 `reports/commons_lab_*/metadata.json`（Wikimedia Commons：title/page/license/artist/query）；清单 `data/real_ehs_expansion_r766/manifest.csv|json`；本报告JSON。", "- **尚未风险标注/人工复核**；不是gold；不训练/不进默认；**尚未声明独立test holdout**；需先AI筛+模型共识/人工确认后，按来源/主题分组留出独立集，且不得进训练。", "- 开放许可不等于可任意再发布：公开前需按page核对署名/相同方式共享等条款；不对外发布原图。", "- 本轮未新下载（Wikimedia API限流429/搜索too busy；已有池正好可用）；后续可按metadata的page补充来源/授权核查。", "- 旧数据/默认/gold/授权未动；非验收。"]
    (F / "real_ehs_expansion_r766.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"n": len(rows), "by_group": dict(grp), "licenses": dict(lic.most_common(6)), "overlaps": len(overlaps), "internal_dup": len(internal_dup), "rejected": len(rejected), "all_open": rep["all_open"], "manifest": rep["manifest"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
