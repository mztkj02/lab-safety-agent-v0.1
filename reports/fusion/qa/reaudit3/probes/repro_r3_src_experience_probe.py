"""R3 src-experience read-only probe (HEAD 31b872a).

Imports production modules only; never writes inside the repo.
Run:
  .venv\\Scripts\\python.exe reports/fusion/qa/reaudit3/probes/repro_r3_src_experience_probe.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT / "src"))
sys.stdout.reconfigure(encoding="utf-8")

import experience_dataset as ds  # noqa: E402
import experience_eval as ev  # noqa: E402
import experience_ablation as ab  # noqa: E402


def _block(rows, labels):
    return {
        "metrics": ev.score(rows, labels),
        "rows": rows,
        "errors": [{"id": r["id"], "error": r.get("error", "")} for r in rows if not r.get("ok")],
        "avg_seconds": 1.0,
    }


def f1_verdict_recheck():
    v = ev._verdict(-2 / 43, 0.02, 0.0, n_total=43, n_normal=25, n_risk=18,
                    ci_lo=-0.10, ci_hi=-0.005, d_miss=0.0, mc_p=0.5)
    print("[F1] R2-EXP-01 recheck _verdict(-2/43, +0.02, CI<0) =", v)
    ok = ev._verdict(2 / 43, 0.0, 0.0, n_total=43, n_normal=25, n_risk=18,
                     ci_lo=0.01, ci_hi=0.10, d_miss=0.0, mc_p=0.05)
    print("[F1] positive control (d_acc=+2/43, CI>0) =", ok)


def f2_full_vs_with_exp():
    exp = json.loads((ROOT / "dataset" / "experience.json").read_text(encoding="utf-8"))
    vs = ab.build_variants(exp)
    rec = ev.load_eval_records()[0]
    sp = ev.build_system_prompt(rec, "with_exp", exp)
    print("[F2] len(prompt_block)=%d len(prompt_block_full)=%d len(variants['full'])=%d"
          % (len(exp["prompt_block"]), len(exp["prompt_block_full"]), len(vs["full"])))
    print("[F2] variants['full']==prompt_block_full:", vs["full"] == exp["prompt_block_full"],
          "| ==prompt_block:", vs["full"] == exp["prompt_block"])
    print("[F2] eval with_exp prompt contains prompt_block:", exp["prompt_block"] in sp,
          "| contains prompt_block_full:", exp["prompt_block_full"] in sp)
    for key in ("prompt_block", "prompt_block_full"):
        s = exp[key]
        print("[F2] %s: FP=%d confirmed=%d misclassification=%d total=%d"
              % (key, s.count("### 误报模式"), s.count("### 人工复核确认"),
                 s.count("### 改判模式"),
                 s.count("### 误报模式") + s.count("### 人工复核确认") + s.count("### 改判模式")))
    print("[F2] meta.source_counts.lessons =", exp["meta"]["source_counts"]["lessons"])


def f3_model_failure_omitted():
    rows = [{"id": "r1", "gold": "normal", "ok": True, "pred": "normal",
             "error": "", "seconds": 1.0}]
    b = _block(rows, ["normal"])
    payload = {
        "meta": {"generated_at": "probe", "eval_file": "dataset/eval_test.jsonl",
                 "total_records": 1, "lessons": 16, "hard_negatives": 23,
                 "rules": 8, "prompt_chars": 4568, "labels": ["normal"]},
        "results": [
            {"model": "BrokenModel", "modes": {},
             "errors": [{"error": "boom: missing api key"}]},
            {"model": "GoodModel",
             "modes": {"zero_shot": b, "with_exp": b}},
        ],
    }
    md = ev.render_markdown(payload)
    print("[F3] BrokenModel listed in models line:", "BrokenModel" in md,
          "| error text present:", "boom" in md)
    section = md.split("## 失败调用", 1)[1].strip().splitlines()
    print("[F3] 失败调用 section starts:", section[:2])


def f3b_variant_failure_omitted():
    rows = [{"id": "r1", "gold": "normal", "ok": True, "pred": "normal",
             "error": "", "seconds": 1.0}]
    b = _block(rows, ["normal"])
    meta_variants = {n: {"lessons": 0, "chars": 10, "desc": "x"} for n in ab.VARIANTS}
    payload = {
        "meta": {"generated_at": "probe", "total_records": 1, "variants": meta_variants},
        "results": [{"model": "M", "variants": {"full": b, "no_misclass": None}}],
    }
    md = ab.render_report(payload)
    print("[F3b] metric row for no_misclass present:",
          "| M | no_misclass |" in md,
          "| failure marker present:", "失败：" in md or "error" in md.lower())


def f4_avg_seconds():
    records = ev.load_eval_records()[:2]
    state = {"i": 0}

    def fake_call(llm, system_prompt, user_prompt, image_path):
        i = state["i"]
        state["i"] += 1
        if i == 0:
            return {"ok": True,
                    "answer": {"risk_type": "normal", "severity": "normal",
                               "evidence": "", "location": ""},
                    "error": "", "seconds": 1.0}
        return {"ok": False, "error": "timeout", "answer": {}, "seconds": 100.0}

    orig_make, orig_call = ev.make_llm, ev.call_model
    ev.make_llm = lambda model: object()
    ev.call_model = fake_call
    try:
        res = ev.run_model("Fake", records, {"prompt_block": "x"},
                           modes=("with_exp",), concurrency=1, progress=False)
    finally:
        ev.make_llm, ev.call_model = orig_make, orig_call
    b = res["modes"]["with_exp"]
    rows = b["rows"]
    print("[F4] ok=%d failed=%d avg_seconds=%s mean_all=%.2f"
          % (sum(1 for r in rows if r["ok"]), sum(1 for r in rows if not r["ok"]),
             b["avg_seconds"], sum(r["seconds"] for r in rows) / len(rows)))

    state["i"] = 0

    def fail_call(llm, system_prompt, user_prompt, image_path):
        return {"ok": False, "error": "timeout", "answer": {}, "seconds": 100.0}

    ev.make_llm = lambda model: object()
    ev.call_model = fail_call
    try:
        res2 = ev.run_model("Fake", records, {"prompt_block": "x"},
                            modes=("with_exp",), concurrency=1, progress=False)
    finally:
        ev.make_llm, ev.call_model = orig_make, orig_call
    print("[F4] all-failed avg_seconds =", res2["modes"]["with_exp"]["avg_seconds"])


def f5_substring_leak_false_positive():
    try:
        ds.check_no_leakage({"labels_index": [{"sample_id": "synth_confuse_04x"}]},
                            {"synth_confuse_04"})
        print("[F5] no raise")
    except RuntimeError as err:
        print("[F5] raised RuntimeError on a dev-only id:", str(err)[:100])


def f6_whitespace_risk_type():
    class Fake:
        def analyze_image(self, prompt, image_path, task=""):
            return {"risk_type": "   ", "severity": "normal", "evidence": "", "location": ""}

    out = ev.call_model(Fake(), "sys", "user", ROOT / "data" / "x.jpg")
    print("[F6] call_model ok=%r answer.risk_type=%r"
          % (out["ok"], out["answer"].get("risk_type", "")))
    m = ev.score([{"id": "r1", "gold": "normal", "ok": out["ok"],
                   "pred": out["answer"].get("risk_type", "")}], ["normal"])
    print("[F6] normal gold: failed=%d fpr=%s false_positive_ids=%s"
          % (m["failed"], m["fpr"], m["false_positive_ids"]))
    m2 = ev.score([{"id": "r2", "gold": "ppe_missing", "ok": out["ok"],
                    "pred": out["answer"].get("risk_type", "")}], ["ppe_missing"])
    print("[F6] risk gold: failed=%d miss_rate=%s per_class.recall=%s"
          % (m2["failed"], m2["miss_rate"], m2["per_class"]["ppe_missing"]["recall"]))


def f7_limit_not_marked():
    recs = ev.stratified_limit(ev.load_eval_records(), 10)
    payload = {
        "meta": {"generated_at": "probe", "eval_file": "dataset/eval_test.jsonl",
                 "total_records": len(recs), "lessons": 16, "hard_negatives": 23,
                 "rules": 8, "prompt_chars": 4568,
                 "labels": list(dict.fromkeys(r["gold"]["risk_type"] for r in recs))},
        "results": [],
    }
    md = ev.render_markdown(payload)
    print("[F7] limit 10 returns", len(recs), "records; report header:",
          [l for l in md.splitlines() if "测试集：" in l][0])
    print("[F7] mentions subset/limit:", ("子集" in md) or ("limit" in md.lower()))


def f8_gbk_stdout_crash():
    import subprocess

    base = [
        "import sys,tempfile",
        "from pathlib import Path",
        "sys.path.insert(0,'src')",
        "import experience_eval as ev",
        "class Fake:",
        "    def analyze_image(self,prompt,image_path,task=''):",
        "        return {'risk_type':'normal','severity':'normal','evidence':'e','location':'l'}",
        "ev.make_llm=lambda m: Fake()",
        "d=Path(tempfile.mkdtemp(prefix='r3enc_'))",
    ]
    for tag, quiet in (("progress-on", False), ("quiet", True)):
        tail = "ev.main(['--models','Fake','--modes','with_exp','--limit','1','--out',str(d)]" + (
            " + ['--quiet']" if quiet else "") + ")"
        r = subprocess.run([sys.executable, "-c", "\n".join(base + [tail])],
                           cwd=str(ROOT), capture_output=True)
        out = r.stdout.decode("gbk", "replace") + r.stderr.decode("utf-8", "replace")
        errs = [l for l in out.splitlines() if "UnicodeEncodeError" in l]
        failed = [l for l in out.splitlines() if "2713" in l or "整体失败" in l]
        print("[F8] %s child returncode = %s" % (tag, r.returncode))
        print("[F8] %s last error = %s" % (tag, (errs[-1][:160] if errs else "<none>")))
        if failed:
            print("[F8] %s model-failed line = %s" % (tag, failed[-1][:160]))


if __name__ == "__main__":
    f1_verdict_recheck()
    f2_full_vs_with_exp()
    f3_model_failure_omitted()
    f3b_variant_failure_omitted()
    f4_avg_seconds()
    f5_substring_leak_false_positive()
    f6_whitespace_risk_type()
    f7_limit_not_marked()
    f8_gbk_stdout_crash()
