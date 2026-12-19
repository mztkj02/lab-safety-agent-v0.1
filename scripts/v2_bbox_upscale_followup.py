#!/usr/bin/env python3
"""Upscale 2.5x followup for the 10 unclear V2 bbox AI pre-audit samples (NOT human/gold/acceptance)."""
import json, os, sys
from collections import Counter
from pathlib import Path
from PIL import Image
ROOT = Path(__file__).resolve().parents[1]; F = ROOT / "reports/fusion"; sys.path.insert(0, str(ROOT / "scripts"))
from v2_bbox_semantic_ai_audit import call, MODEL  # noqa: E402

def main():
    key = os.environ.get("COMMANDCODE_API_KEY", ""); assert key, "COMMANDCODE_API_KEY missing in process env"
    d = json.loads((F / "v2_bbox_semantic_ai_audit.json").read_text(encoding="utf-8")); rows = [r for r in d["rows"] if r["verdict"] == "unclear"]; assert len(rows) == 10
    wd = F / "v2_bbox_semantic_ai_audit_work/upscaled"; wd.mkdir(parents=True, exist_ok=True)
    out = {"note": "upscale 2.5x followup for unclear boxes only; AI pre-audit not human/gold/acceptance", "model": MODEL, "rows": [], "summary": {}}
    for r in rows:
        im = Image.open(ROOT / r["crop_path"]).convert("RGB"); W, H = im.size; up = im.resize((int(W * 2.5), int(H * 2.5)), Image.Resampling.LANCZOS); cp = wd / (Path(r["crop_path"]).stem + "_2p5x.jpg"); up.save(cp, quality=92)
        rr = call(cp, key); parsed = rr.get("parsed") if isinstance(rr.get("parsed"), dict) else {}; v = parsed.get("is_lab_container"); verdict = "true" if v is True else ("false" if v is False else ("unclear" if isinstance(v, str) and "unclear" in v.lower() else "parse_fail"))
        out["rows"].append({"sample_no": r["sample_no"], "contact_index": r["contact_index"], "box_id": r["box_id"], "cls": r["cls"], "conf": r["conf"], "orig_verdict": "unclear", "new_verdict": verdict, "new_parsed": rr.get("parsed"), "vlm_ok": rr["ok"], "error": rr["error"], "elapsed_ms": rr.get("elapsed_ms"), "new_crop_path": str(cp.relative_to(ROOT))})
        print(r["sample_no"], r["contact_index"], "b" + str(r["box_id"]), r["cls"], r["conf"], "->", verdict, parsed.get("object_type"), parsed.get("evidence_visible"), "err", rr["error"], flush=True)
    orig = Counter(r["verdict"] for r in d["rows"]); newc = Counter(x["new_verdict"] for x in out["rows"])
    ok = [x for x in out["rows"] if x["vlm_ok"] and isinstance(x["new_parsed"], dict)]
    # combined final counts: replace original unclear by new verdicts
    tf = orig["true"] + sum(1 for x in ok if x["new_verdict"] == "true"); ff = orig["false"] + sum(1 for x in ok if x["new_verdict"] == "false"); uf = orig["unclear"] - len(ok) + sum(1 for x in ok if x["new_verdict"] == "unclear") + sum(1 for x in out["rows"] if not x["vlm_ok"])
    out["summary"] = {"orig_counts": dict(orig), "upscale_new_counts": dict(newc), "upscale_vlm_ok": len(ok), "combined_final_counts": {"true": tf, "false": ff, "unclear": uf}, "valid_rate_excl_unclear": round(tf / (tf + ff), 4) if tf + ff else None, "valid_rate_all_24": round(tf / 24, 4)}
    (F / "v2_bbox_semantic_upscale_followup.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    md = ["# V2框AI预审：10个unclear的2.5×上采样重审（非人工/非验收）", "", "- 仅对unclear10框做2.5×Lanczos上采样后同prompt再问CommandCode V4.1 Flash；AI预审不是人工validity/gold/acceptance；post-hoc。", "", f"- 原24框 true{orig['true']}/false{orig['false']}/unclear{orig['unclear']}；上采样重审ok {len(ok)}/10，新结果：{dict(newc)}；合并后 true{tf}/false{ff}/unclear{uf}；清晰可判valid率 {out['summary']['valid_rate_excl_unclear']}；全体24框valid率 {out['summary']['valid_rate_all_24']}。", "", "| sample | # | box | 类/conf | 新verdict | 类型 | 可见 |", "|---:|---|---|---|---|---|---|"]
    for x in out["rows"]:
        p = x["new_parsed"] if isinstance(x["new_parsed"], dict) else {}; md.append(f"| {x['sample_no']} | {x['contact_index']} | {x['box_id']} | {x['cls']}/{x['conf']} | {x['new_verdict']} | {p.get('object_type','')} | {str(p.get('evidence_visible',''))[:50]} |")
    md += ["", "- 结论：看上采样是否把unclear转成可判、最终valid率是否≥80%全eligible；无论结果，AI预审≠人审，仍必须用户bbox确认。"]
    (F / "v2_bbox_semantic_upscale_followup.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("SUMMARY", json.dumps(out["summary"], ensure_ascii=False))

if __name__ == "__main__":
    main()
