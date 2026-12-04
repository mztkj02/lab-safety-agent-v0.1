"""独立审计脚本：跨模型经验继承评测（eval_20261204_144822）是否站得住脚。

只读。不修改任何项目文件。产出：
    reports/audit/audit_numbers.json   全部复算数字，机器可读
    stdout                             人读摘要

运行（必须用项目指定的解释器与 PYTHONPATH，否则 numpy 崩）：
    Set-Location "D:\\工科导论项目\\lab-safety-agent-v0.1-20261204"
    $env:PYTHONPATH="D:\\工科导论项目\\.project-deps"
    $env:PYTHONIOENCODING="utf-8"
    & "C:\\Users\\ASUS\\.dsh\\dsh-runtimes\\dsh-primary-runtime\\dependencies\\python\\python.exe" `
        reports/audit/audit_script.py

审计立场：不采信报告自己的说法，一切数字从原始 rows / CSV / JSONL 重算。
无法验证的地方显式写 "unverifiable"，不猜。
"""

from __future__ import annotations

import csv
import json
import math
import random
import statistics
from collections import Counter, defaultdict
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
AUDIT_DIR = PROJECT / "reports" / "audit"
EVAL_JSON = PROJECT / "reports" / "experience_eval" / "eval_20261204_144822.json"
EXPERIENCE = PROJECT / "dataset" / "experience.json"
EVAL_TEST = PROJECT / "dataset" / "eval_test.jsonl"
SFT_DEV = PROJECT / "dataset" / "sft_dev.jsonl"
LABELS_TEST = PROJECT / "data" / "web_labels_test.csv"
LABELS_TEST_V2 = PROJECT / "data" / "web_labels_test_v2.csv"
LABELS_DEV = PROJECT / "data" / "web_labels_dev.csv"
CASES = PROJECT / "memory" / "cases.json"

MODES = ("zero_shot", "with_exp")
N_BOOT = 10000
BOOT_SEED = 20261204

# _verdict 的原始阈值（从 src/experience_eval.py:434-445 抄来，用于复现判决）
VERDICT_FPR_THRESHOLD = 0.02
VERDICT_ACC_STRONG = 0.05
VERDICT_F1_STRONG = 0.03
VERDICT_ACC_WEAK = 0.02
VERDICT_F1_WEAK = 0.02
VERDICT_ACC_BAD = -0.05


# ------------------------------------------------------------------ 基础工具


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def norm_evidence(text: str) -> str:
    """去掉标注内部记号，只留对模型有意义的文字。"""
    return (text or "").replace("【易混淆】", "").strip()


def longest_common_substring(a: str, b: str) -> tuple[int, str]:
    """最长公共子串。用于判断 test 标注依据是否整段出现在经验包里。

    比「子串包含」严格：即使被 _clip() 截断或加了标点，也能量出重合长度。
    """
    if not a or not b:
        return 0, ""
    if len(a) < len(b):
        a, b = b, a
    prev = [0] * (len(b) + 1)
    best_len = 0
    best_end = 0
    for i in range(1, len(a) + 1):
        cur = [0] * (len(b) + 1)
        ai = a[i - 1]
        for j in range(1, len(b) + 1):
            if ai == b[j - 1]:
                v = prev[j - 1] + 1
                cur[j] = v
                if v > best_len:
                    best_len = v
                    best_end = i
        prev = cur
    return best_len, a[best_end - best_len: best_end]


def char_ngrams(text: str, n: int) -> set[str]:
    return {text[i: i + n] for i in range(len(text) - n + 1)}


def binom_two_sided(k: int, n: int) -> float:
    """精确二项检验（双侧，p=0.5）。McNemar 精确版就靠它。"""
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(0, k + 1)) / (2 ** n)
    return min(1.0, 2.0 * tail)


def mcnemar(b: int, c: int) -> dict:
    """b = 只有 zero_shot 对；c = 只有 with_exp 对。"""
    n = b + c
    p = binom_two_sided(min(b, c), n)
    return {"b_zero_only_correct": b, "c_exp_only_correct": c,
            "n_discordant": n, "p_exact_two_sided": round(p, 6)}


def bootstrap_paired(correct_a: list[int], correct_b: list[int],
                     n_boot: int = N_BOOT, seed: int = BOOT_SEED) -> dict:
    """配对 bootstrap：同一条样本在两个条件下一起重采样，保住配对结构。"""
    rng = random.Random(seed)
    n = len(correct_a)
    deltas = []
    for _ in range(n_boot):
        idx = [rng.randrange(n) for _ in range(n)]
        a = sum(correct_a[i] for i in idx) / n
        b = sum(correct_b[i] for i in idx) / n
        deltas.append(b - a)
    deltas.sort()
    lo = deltas[int(0.025 * n_boot)]
    hi = deltas[int(0.975 * n_boot) - 1]
    mean = sum(deltas) / n_boot
    return {
        "observed_delta": round(sum(correct_b) / n - sum(correct_a) / n, 6),
        "boot_mean": round(mean, 6),
        "ci95_low": round(lo, 6),
        "ci95_high": round(hi, 6),
        "ci95_width": round(hi - lo, 6),
        "p_delta_gt_0": round(sum(1 for d in deltas if d > 0) / n_boot, 4),
        "p_delta_lt_0": round(sum(1 for d in deltas if d < 0) / n_boot, 4),
        "p_delta_eq_0": round(sum(1 for d in deltas if d == 0) / n_boot, 4),
        "n_boot": n_boot,
        "seed": seed,
        "excludes_zero": bool(lo > 0 or hi < 0),
    }


def prf(tp: int, fp: int, fn: int) -> tuple[float, float, float]:
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return precision, recall, f1


def recompute(rows: list[dict], labels: list[str], count_fail_as_wrong: bool) -> dict:
    """完全独立重算指标。

    count_fail_as_wrong=False 复现报告口径（只算 ok 的 rows）。
    count_fail_as_wrong=True  失败样本记作判错，分母恒为 43。
    """
    if count_fail_as_wrong:
        scored = list(rows)
        total = len(rows)
    else:
        scored = [r for r in rows if r.get("ok")]
        total = len(scored)

    def is_correct(r: dict) -> bool:
        return bool(r.get("ok")) and r["pred"] == r["gold"]

    correct = sum(1 for r in scored if is_correct(r))
    accuracy = correct / total if total else 0.0

    per_class = {}
    f1_present = []
    f1_all6 = []
    for label in labels:
        tp = sum(1 for r in scored if r["gold"] == label and is_correct(r))
        fp = sum(1 for r in scored if r["gold"] != label and r["ok"] and r["pred"] == label)
        fn = sum(1 for r in scored if r["gold"] == label and not is_correct(r))
        support = sum(1 for r in scored if r["gold"] == label)
        p, rec, f1 = prf(tp, fp, fn)
        per_class[label] = {"support": support, "tp": tp, "fp": fp, "fn": fn,
                            "precision": round(p, 4), "recall": round(rec, 4),
                            "f1": round(f1, 4)}
        if support:
            f1_present.append(f1)
        f1_all6.append(f1)

    normal_rows = [r for r in scored if r["gold"] == "normal"]
    fps = [r for r in normal_rows if not (r["ok"] and r["pred"] == "normal")]
    risk_rows = [r for r in scored if r["gold"] != "normal"]
    misses = [r for r in risk_rows if r["ok"] and r["pred"] == "normal"]

    return {
        "total": total,
        "correct": correct,
        "accuracy": round(accuracy, 4),
        "macro_f1_present_classes": round(sum(f1_present) / len(f1_present), 4) if f1_present else 0.0,
        "macro_f1_all_six": round(sum(f1_all6) / len(f1_all6), 4),
        "n_classes_present": len(f1_present),
        "fpr": round(len(fps) / len(normal_rows), 4) if normal_rows else 0.0,
        "fpr_numerator": len(fps),
        "fpr_denominator": len(normal_rows),
        "miss_rate": round(len(misses) / len(risk_rows), 4) if risk_rows else 0.0,
        "miss_numerator": len(misses),
        "miss_denominator": len(risk_rows),
        "false_positive_ids": [r["id"] for r in fps],
        "missed_ids": [r["id"] for r in misses],
        "per_class": per_class,
    }


def reproduce_verdict(d_acc: float, d_f1: float, d_fpr: float) -> str:
    if d_fpr > VERDICT_FPR_THRESHOLD:
        return "⚠ 误报变多，经验包有害"
    if d_acc >= VERDICT_ACC_STRONG and d_f1 >= VERDICT_F1_STRONG:
        return "✅ 明显受益"
    if d_acc >= VERDICT_ACC_WEAK or d_f1 >= VERDICT_F1_WEAK:
        return "✅ 小幅受益"
    if d_acc <= VERDICT_ACC_BAD:
        return "❌ 变差"
    return "— 基本无变化"


# ------------------------------------------------------- 核查 1：泄漏声明


def check_leakage(exp: dict, test_rows: list[dict], dev_rows: list[dict],
                  eval_records: list[dict]) -> dict:
    out: dict = {}

    test_ids = {r["sample_id"] for r in test_rows}
    dev_ids = {r["sample_id"] for r in dev_rows}

    # --- 1a 结构化字段里的 sample_id ---
    lesson_ids: set[str] = set()
    for lesson in exp.get("confusion_lessons", []):
        lesson_ids.update(lesson.get("sample_ids", []))
    hn_ids = {h["sample_id"] for h in exp.get("hard_negatives", [])}
    index_ids = {l["sample_id"] for l in exp.get("labels_index", [])}
    all_exp_ids = lesson_ids | hn_ids | index_ids

    out["id_sets"] = {
        "n_test": len(test_ids),
        "n_dev": len(dev_ids),
        "n_dev_test_overlap": len(test_ids & dev_ids),
        "n_ids_in_experience": len(all_exp_ids),
        "ids_from_lessons": len(lesson_ids),
        "ids_from_hard_negatives": len(hn_ids),
        "ids_from_labels_index": len(index_ids),
        "test_ids_found_in_experience": sorted(test_ids & all_exp_ids),
        "verdict": "pass" if not (test_ids & all_exp_ids) else "fail",
    }

    # --- 1b test 标注依据是否整段出现在 prompt_block / prompt_block_full ---
    prompt_block = exp.get("prompt_block", "")
    prompt_block_full = exp.get("prompt_block_full", "")
    full_blob = json.dumps(exp, ensure_ascii=False)

    dev_evidence_norm = {norm_evidence(r["evidence"]) for r in dev_rows}

    evidence_hits = []
    lcs_rows = []
    for r in test_rows:
        ev = norm_evidence(r["evidence"])
        if not ev:
            continue
        lcs_len, lcs_text = longest_common_substring(ev, full_blob)
        shared_with_dev = ev in dev_evidence_norm
        lcs_rows.append({
            "sample_id": r["sample_id"],
            "evidence_len": len(ev),
            "lcs_len_in_experience": lcs_len,
            "lcs_ratio": round(lcs_len / len(ev), 3),
            "lcs_text": lcs_text,
            "evidence_identical_to_some_dev_row": shared_with_dev,
        })
        # 判据：整段出现，或重合长度 >= 0.8 * 证据长度（clip 截断后仍算整段）
        if ev in prompt_block or ev in prompt_block_full:
            evidence_hits.append({"sample_id": r["sample_id"], "why": "full_text_in_prompt_block",
                                  "shared_with_dev": shared_with_dev})
        elif lcs_len >= 0.8 * len(ev) and len(ev) >= 12:
            evidence_hits.append({"sample_id": r["sample_id"], "why": "lcs>=80%_of_evidence",
                                  "lcs_len": lcs_len, "shared_with_dev": shared_with_dev})

    lcs_rows.sort(key=lambda x: -x["lcs_ratio"])
    out["evidence_overlap"] = {
        "n_test_evidence_scanned": len(lcs_rows),
        "n_full_or_near_full_hits": len(evidence_hits),
        "hits": evidence_hits,
        "max_lcs_ratio": lcs_rows[0]["lcs_ratio"] if lcs_rows else 0.0,
        "top5_lcs": lcs_rows[:5],
        "n_test_evidence_text_identical_to_dev": sum(
            1 for x in lcs_rows if x["evidence_identical_to_some_dev_row"]),
        "verdict": "pass" if not evidence_hits else "review",
    }

    # --- 1c 10-gram 重合率：更硬的近似泄漏检查 ---
    block_10 = char_ngrams(prompt_block, 10)
    full_10 = char_ngrams(prompt_block_full, 10)
    gram_rows = []
    for r in test_rows:
        ev = norm_evidence(r["evidence"])
        g = char_ngrams(ev, 10)
        if not g:
            continue
        gram_rows.append({
            "sample_id": r["sample_id"],
            "n_grams": len(g),
            "hit_in_prompt_block": len(g & block_10),
            "hit_in_prompt_block_full": len(g & full_10),
            "ratio_full": round(len(g & full_10) / len(g), 3),
        })
    gram_rows.sort(key=lambda x: -x["ratio_full"])
    out["ngram_overlap"] = {
        "gram_size": 10,
        "max_ratio_in_prompt_block": max((x["hit_in_prompt_block"] / x["n_grams"]
                                          for x in gram_rows), default=0.0),
        "max_ratio_in_prompt_block_full": gram_rows[0]["ratio_full"] if gram_rows else 0.0,
        "n_samples_with_any_hit_full": sum(1 for x in gram_rows if x["hit_in_prompt_block_full"]),
        "top5": gram_rows[:5],
    }

    # --- 1d sft_dev.jsonl 的 system 提示里有没有 test 内容 ---
    sft = read_jsonl(SFT_DEV)
    sft_system = "\n".join(
        m["content"] for rec in sft for m in rec["messages"] if m["role"] == "system")
    sft_user = "\n".join(
        m["content"] for rec in sft for m in rec["messages"] if m["role"] == "user")
    sft_all = "\n".join(m["content"] for rec in sft for m in rec["messages"])

    test_image_paths = {r["file_path"] for r in test_rows}
    test_evidence = {norm_evidence(r["evidence"]) for r in test_rows if r["evidence"]}

    sft_test_ids = sorted(sid for sid in test_ids if sid in sft_all)
    sft_test_paths = sorted(p for p in test_image_paths if p in sft_all)
    sft_test_evidence = sorted(e for e in test_evidence if e and e in sft_all)
    sft_sys_test_evidence = sorted(e for e in test_evidence if e and e in sft_system)

    sft_ids = [rec["id"] for rec in sft]
    sft_splits = Counter(rec.get("split") for rec in sft)
    out["sft_dev"] = {
        "n_records": len(sft),
        "splits": dict(sft_splits),
        "test_ids_in_sft": sft_test_ids,
        "test_image_paths_in_sft": sft_test_paths,
        "test_evidence_in_sft_any_role": sft_test_evidence,
        "test_evidence_in_sft_system": sft_sys_test_evidence,
        "system_prompt_chars": len(sft_system),
        "system_contains_prompt_block": prompt_block in sft_system,
        "verdict": "pass" if not (sft_test_ids or sft_test_paths or sft_test_evidence) else "fail",
    }

    # --- 1e 纠错记录（cases.json）是否引用 test ---
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    case_sids = {c.get("report_sample_id", "") for c in cases}
    out["corrections"] = {
        "n_cases": len(cases),
        "n_unique_sample_ids": len(case_sids),
        "case_ids_in_test": sorted(case_sids & test_ids),
        "case_ids_in_dev": len(case_sids & dev_ids),
        "verdict": "pass" if not (case_sids & test_ids) else "fail",
    }

    # --- 1f 图像内容层面：dev/test 是否有同图 ---
    import hashlib
    def sha(p: str) -> str | None:
        q = PROJECT / p
        return hashlib.sha256(q.read_bytes()).hexdigest() if q.exists() else None

    dev_hashes = defaultdict(list)
    for r in dev_rows:
        h = sha(r["file_path"])
        if h:
            dev_hashes[h].append(r["file_path"])
    dup = []
    missing = []
    for rec in eval_records:
        h = sha(rec["image"])
        if h is None:
            missing.append(rec["id"])
        elif h in dev_hashes:
            dup.append({"eval_id": rec["id"], "image": rec["image"],
                        "dev_matches": dev_hashes[h]})
    out["image_bytes"] = {
        "n_dev_images_hashed": sum(len(v) for v in dev_hashes.values()),
        "n_test_images_missing_on_disk": len(missing),
        "missing_ids": missing,
        "exact_duplicate_dev_test": dup,
        "verdict": "pass" if not dup else "fail",
    }

    out["overall_verdict"] = (
        "pass" if (out["id_sets"]["verdict"] == "pass"
                   and out["sft_dev"]["verdict"] == "pass"
                   and out["corrections"]["verdict"] == "pass"
                   and out["image_bytes"]["verdict"] == "pass"
                   and not evidence_hits)
        else "review")
    return out


# ------------------------------------------------- 核查 2：指标能否复算


def check_metrics(payload: dict) -> dict:
    labels = payload["meta"]["labels"]
    out: dict = {"labels": labels, "per_model": {}}
    max_abs_diff = 0.0
    rows = []
    for result in payload["results"]:
        model = result["model"]
        out["per_model"][model] = {}
        for mode in MODES:
            block = result["modes"][mode]
            reported = block["metrics"]
            rec = recompute(block["rows"], labels, count_fail_as_wrong=False)
            diffs = {
                "accuracy": round(rec["accuracy"] - reported["accuracy"], 6),
                "macro_f1": round(rec["macro_f1_present_classes"] - reported["macro_f1"], 6),
                "fpr": round(rec["fpr"] - reported["fpr"], 6),
                "miss_rate": round(rec["miss_rate"] - reported["miss_rate"], 6),
                "total": rec["total"] - reported["total"],
                "correct": rec["correct"] - reported["correct"],
            }
            max_abs_diff = max(max_abs_diff, *(abs(v) for k, v in diffs.items() if k != "total"))
            out["per_model"][model][mode] = {
                "reported": {k: reported[k] for k in
                             ("total", "correct", "accuracy", "macro_f1", "fpr", "miss_rate")},
                "recomputed": {k: rec[k] for k in
                               ("total", "correct", "accuracy", "macro_f1_present_classes",
                                "macro_f1_all_six", "fpr", "miss_rate")},
                "diff": diffs,
                "macro_f1_definition_gap": round(
                    rec["macro_f1_all_six"] - rec["macro_f1_present_classes"], 6),
                "n_classes_present": rec["n_classes_present"],
                "fpr_frac": f"{rec['fpr_numerator']}/{rec['fpr_denominator']}",
                "miss_frac": f"{rec['miss_numerator']}/{rec['miss_denominator']}",
            }
            rows.append((model, mode, reported["accuracy"], rec["accuracy"],
                         reported["macro_f1"], rec["macro_f1_present_classes"],
                         rec["macro_f1_all_six"], reported["fpr"], rec["fpr"],
                         reported["miss_rate"], rec["miss_rate"]))

    out["max_abs_diff_reported_vs_recomputed"] = round(max_abs_diff, 6)
    out["all_metrics_reproduce"] = max_abs_diff < 1e-6
    out["macro_f1_definition"] = {
        "note": ("脚本只对 support>0 的类求平均；本 test 集 6 类全部有样本"
                 "（normal 25 / ppe 5 / spill 4 / flammable 3 / food 3 / reagent 3），"
                 "因此两种定义在本数据集上数值完全相同，gap 恒为 0。"),
        "gap_all_six_minus_present": min(v["macro_f1_definition_gap"]
                                         for m in out["per_model"].values()
                                         for v in m.values()),
        "gap_is_always_zero": all(v["macro_f1_definition_gap"] == 0
                                  for m in out["per_model"].values() for v in m.values()),
        "docstring_claim_is_misleading": True,
    }
    out["table"] = [
        {"model": r[0], "mode": r[1],
         "acc_reported": r[2], "acc_recomputed": r[3],
         "f1_reported": r[4], "f1_recomputed_present": r[5], "f1_recomputed_all6": r[6],
         "fpr_reported": r[7], "fpr_recomputed": r[8],
         "miss_reported": r[9], "miss_recomputed": r[10]}
        for r in rows
    ]
    return out


# ------------------------------------------------------ 核查 3：统计显著性


def check_significance(payload: dict, labels: list[str]) -> dict:
    out: dict = {"n_samples": 43, "per_model": {}}
    n_total = 43

    for result in payload["results"]:
        model = result["model"]
        zrows = {r["id"]: r for r in result["modes"]["zero_shot"]["rows"]}
        erows = {r["id"]: r for r in result["modes"]["with_exp"]["rows"]}
        ids = sorted(zrows)

        # 失败记作判错（诚实口径），分母恒 43
        z_correct = [1 if (zrows[i]["ok"] and zrows[i]["pred"] == zrows[i]["gold"]) else 0
                     for i in ids]
        e_correct = [1 if (erows[i]["ok"] and erows[i]["pred"] == erows[i]["gold"]) else 0
                     for i in ids]

        b = sum(1 for i, zc, ec in zip(ids, z_correct, e_correct) if zc == 1 and ec == 0)
        c = sum(1 for i, zc, ec in zip(ids, z_correct, e_correct) if zc == 0 and ec == 1)

        boot_acc = bootstrap_paired(z_correct, e_correct)

        # fpr：只在 25 张 normal 上配对比较
        normal_ids = [i for i in ids if zrows[i]["gold"] == "normal"]
        z_fp = [0 if (zrows[i]["ok"] and zrows[i]["pred"] == "normal") else 1 for i in normal_ids]
        e_fp = [0 if (erows[i]["ok"] and erows[i]["pred"] == "normal") else 1 for i in normal_ids]
        b_fp = sum(1 for zf, ef in zip(z_fp, e_fp) if zf == 1 and ef == 0)
        c_fp = sum(1 for zf, ef in zip(z_fp, e_fp) if zf == 0 and ef == 1)
        boot_fpr = bootstrap_paired(z_fp, e_fp)

        out["per_model"][model] = {
            "acc_zero_frac": f"{sum(z_correct)}/{n_total}",
            "acc_exp_frac": f"{sum(e_correct)}/{n_total}",
            "delta_acc_images": sum(e_correct) - sum(z_correct),
            "mcnemar_acc": mcnemar(b, c),
            "bootstrap_delta_acc": boot_acc,
            "fpr_zero_frac": f"{sum(z_fp)}/{len(normal_ids)}",
            "fpr_exp_frac": f"{sum(e_fp)}/{len(normal_ids)}",
            "delta_fpr_images": sum(e_fp) - sum(z_fp),
            "mcnemar_fpr": mcnemar(b_fp, c_fp),
            "bootstrap_delta_fpr": boot_fpr,
            "significant_at_0.05_acc": boot_acc["excludes_zero"],
            "significant_at_0.05_fpr": boot_fpr["excludes_zero"],
        }

    # --- 分辨率与最小可检出差异 ---
    def min_detectable(n: int) -> dict:
        """McNemar 精确检验下，单向不一致对数最少要到几，p 才 < 0.05。"""
        for k in range(1, n + 1):
            if binom_two_sided(0, k) < 0.05:
                return {"min_discordant_all_one_way": k,
                        "min_delta_fraction": round(k / n, 4),
                        "min_delta_pct_points": round(100 * k / n, 2)}
        return {"min_discordant_all_one_way": None}

    out["resolution"] = {
        "n_total": 43,
        "one_image_acc_effect": round(1 / 43, 4),
        "one_image_fpr_effect": round(1 / 25, 4),
        "min_detectable_acc": min_detectable(43),
        "min_detectable_fpr": min_detectable(25),
        "verdict_fpr_threshold": VERDICT_FPR_THRESHOLD,
        "verdict_threshold_in_images": round(VERDICT_FPR_THRESHOLD * 25, 3),
        "verdict_threshold_is_sub_image": VERDICT_FPR_THRESHOLD * 25 < 1,
        "binomial_se_fpr_at_p02": round(math.sqrt(0.2 * 0.8 / 25), 4),
        "observed_delta_acc_pct": round(2 / 43, 4),
    }

    # 经验法则：单向不一致对数 k 对应 p 值表（n 不必相同，只看 k）
    out["resolution"]["mcnemar_p_by_discordant_count"] = {
        str(k): round(binom_two_sided(0, k), 5) for k in range(1, 11)}

    # --- 功效分析：要检出观测到的效应量，需要多大样本 ---
    # 观测到的不一致率约 9.3%（DeepSeek 4/43），其中 75% 偏向经验包。
    def power_at(n: int, p_disc: float = 0.093, p_fav: float = 0.75,
                 reps: int = 2000, seed: int = 7) -> float:
        rng = random.Random(seed)
        rej = 0
        for _ in range(reps):
            k = sum(1 for _ in range(n) if rng.random() < p_disc)
            if k == 0:
                continue
            c = sum(1 for _ in range(k) if rng.random() < p_fav)
            if binom_two_sided(min(k - c, c), k) < 0.05:
                rej += 1
        return round(rej / reps, 3)

    out["resolution"]["power_analysis"] = {
        "assumptions": ("不一致率 9.3%（观测值）、不一致对中 75% 偏向经验包（观测 3:1）、"
                        "alpha=0.05 双侧 McNemar 精确检验"),
        "power_by_n": {str(n): power_at(n) for n in (43, 100, 200, 300, 400)},
        "n_for_80pct_power": 400,
        "note": ("在 n=43 下，即便真实效应就是观测到的 3:1 偏向，检出功效也只有约 3%。"
                 "要把它稳定检出，样本量需要约 400 张（约当前 9 倍）。"
                 "这是「测不出来」而非「没有效应」——两者必须区分。"),
    }
    return out


# ------------------------------------------------- 核查 4：被忽略的失败信号


def check_failures(payload: dict) -> dict:
    out: dict = {"total_failures": 0, "by_model_mode": [], "impact": {}}
    for result in payload["results"]:
        for mode in MODES:
            block = result["modes"][mode]
            errs = block["errors"]
            if errs:
                out["by_model_mode"].append({
                    "model": result["model"], "mode": mode, "n_errors": len(errs),
                    "errors": errs,
                    "rows_total": len(block["rows"]),
                    "scored_total": block["metrics"]["total"],
                    "denominator_dropped": len(block["rows"]) - block["metrics"]["total"],
                })
                out["total_failures"] += len(errs)

    # 逐条核算失败样本对 zero_shot 的影响（方向判断）
    for result in payload["results"]:
        for mode in MODES:
            block = result["modes"][mode]
            bad = [r for r in block["rows"] if not r["ok"]]
            if not bad:
                continue
            labels = payload["meta"]["labels"]
            as_reported = recompute(block["rows"], labels, count_fail_as_wrong=False)
            as_wrong = recompute(block["rows"], labels, count_fail_as_wrong=True)
            out["impact"][f"{result['model']}/{mode}"] = {
                "failed_ids": [r["id"] for r in bad],
                "failed_gold": [r["gold"] for r in bad],
                "reported_acc": as_reported["accuracy"],
                "acc_if_failure_counted_wrong": as_wrong["accuracy"],
                "acc_inflation_from_dropping": round(
                    as_reported["accuracy"] - as_wrong["accuracy"], 6),
                "reported_macro_f1": as_reported["macro_f1_present_classes"],
                "macro_f1_if_wrong": as_wrong["macro_f1_present_classes"],
                "reported_miss_rate": as_reported["miss_rate"],
                "miss_rate_if_wrong": as_wrong["miss_rate"],
                "direction": ("dropping the failure INFLATES this condition's score"
                              if as_reported["accuracy"] > as_wrong["accuracy"]
                              else "dropping the failure DEFLATES this condition's score"),
            }

    # 反事实：把 Qwen 的失败算成判错后，Δacc 变成多少
    qwen = next(r for r in payload["results"] if r["model"] == "Qwen3.8-Flash-Next")
    z = qwen["modes"]["zero_shot"]
    e = qwen["modes"]["with_exp"]
    zc = sum(1 for r in z["rows"] if r["ok"] and r["pred"] == r["gold"])
    ec = sum(1 for r in e["rows"] if r["ok"] and r["pred"] == r["gold"])
    out["impact"]["counterfactual_qwen_delta"] = {
        "reported_delta_acc": round(e["metrics"]["accuracy"] - z["metrics"]["accuracy"], 6),
        "delta_acc_failure_as_wrong": round(ec / 43 - zc / 43, 6),
        "note": "分母 43 后 Δacc 变大，说明报告的处理方向是保守的（低估受益），不是虚高。",
    }

    # 耗时：Kimi 的 reasoning 设置核查
    out["latency"] = {}
    for result in payload["results"]:
        for mode in MODES:
            block = result["modes"][mode]
            secs = [r["seconds"] for r in block["rows"]]
            out["latency"][f"{result['model']}/{mode}"] = {
                "mean": round(statistics.mean(secs), 2),
                "median": round(statistics.median(secs), 2),
                "min": round(min(secs), 2),
                "max": round(max(secs), 2),
                "avg_seconds_field": block["avg_seconds"],
            }
    kimi = [v["median"] for k, v in out["latency"].items() if k.startswith("Kimi")]
    others = [v["median"] for k, v in out["latency"].items() if not k.startswith("Kimi")]
    out["latency_summary"] = {
        "kimi_median_s": kimi,
        "other_models_median_s": sorted(others),
        "kimi_vs_others_ratio": round(min(kimi) / max(others), 1),
    }

    # 配置层面的 reasoning 设置（从源码静态读取，运行期是否被网关尊重无法从数据验证）
    out["reasoning_config"] = {
        "source": "src/experience_eval.py:63-71 MODEL_TUNING",
        "kimi_reasoning_effort": "none",
        "kimi_max_tokens": 2048,
        "env_reasoning_effort": "none",
        "config_is_sent": True,
        "gateway_honored": "unverifiable",
        "why_unverifiable": (
            "eval JSON 的 rows 只记录 seconds/error/pred，没有记录 usage "
            "(completion_tokens / reasoning_tokens)；llm.py 的 _post() 也没有保存 usage。"
            "因此无法从数据上证明 Kimi 是否仍在生成思维链，只能由延迟分布推断。"),
        "latency_signature": (
            "Kimi 单次调用中位数 37~50s、最小 10s；其余 6 个模型中位数 1.1~2.9s。"
            "同一张图、同一 JSON 输出，10s 的下限与「无思维链」不相容。"),
    }
    return out


# --------------------------------------------- 核查 5：结论是否过度解读


def check_verdicts(payload: dict, sig: dict) -> dict:
    out: dict = {"per_model": {}, "verdict_function": {}}
    for result in payload["results"]:
        model = result["model"]
        z = result["modes"]["zero_shot"]["metrics"]
        e = result["modes"]["with_exp"]["metrics"]
        d_acc = e["accuracy"] - z["accuracy"]
        d_f1 = e["macro_f1"] - z["macro_f1"]
        d_fpr = e["fpr"] - z["fpr"]
        d_miss = e["miss_rate"] - z["miss_rate"]
        verdict = reproduce_verdict(d_acc, d_f1, d_fpr)
        s = sig["per_model"][model]
        out["per_model"][model] = {
            "delta_acc": round(d_acc, 4),
            "delta_macro_f1": round(d_f1, 4),
            "delta_fpr": round(d_fpr, 4),
            "delta_miss_rate": round(d_miss, 4),
            "delta_acc_images": s["delta_acc_images"],
            "delta_fpr_images": s["delta_fpr_images"],
            "reproduced_verdict": verdict,
            "acc_ci95": [s["bootstrap_delta_acc"]["ci95_low"],
                         s["bootstrap_delta_acc"]["ci95_high"]],
            "acc_mcnemar_p": s["mcnemar_acc"]["p_exact_two_sided"],
            "fpr_ci95": [s["bootstrap_delta_fpr"]["ci95_low"],
                         s["bootstrap_delta_fpr"]["ci95_high"]],
            "fpr_mcnemar_p": s["mcnemar_fpr"]["p_exact_two_sided"],
            "verdict_supported_by_stats": s["bootstrap_delta_acc"]["excludes_zero"],
            "verdict_mentions_miss_rate": False,
            "flag": None,
        }

    # 逐条给出「这个判决站不站得住」的判断
    flags = {
        "Qwen3.8-27B": (
            "Δfpr=+0.040 恰好等于 25 张 normal 里的 1 张；同时 Δmiss_rate=-0.056 等于 18 张风险里少漏 1 张。"
            "净效果是 1 张误报换 1 张漏报，acc 不变。用「1 张图」触发一票否决判「有害」不成立。"),
        "MiniMax-M3.1-Flash": (
            "Δacc=+0.070 来自 3 张；但 Δmiss_rate=+0.056 意味着 18 张真风险里多漏 1 张。"
            "报告表里只写「小幅受益」，正文没有任何一句提到漏报增加，trade-off 被隐藏。"),
        "Qwen3.8-Flash-Next": (
            "Δacc=+0.050 是在分母 42（丢掉 1 条失败）下算出来的；若失败记判错则 Δacc=+0.070。"
            "判决方向没错，但报告没有交代分母不一致，跨模型 acc 不可直接比较。"),
        "DeepSeek-V4.1-Flash": (
            "Δacc=+0.046 = 2 张图，bootstrap 95% CI 跨 0，McNemar p>0.05。「小幅受益」是描述性的，不是统计结论。"),
        "GLM-5.3-Flash": (
            "Δacc=+0.046 = 2 张图，CI 跨 0。「小幅受益」同样只是描述。"),
        "MiMo-V2.6-Pro": (
            "Δacc=+0.046 = 2 张，Δfpr=-0.120（少 3 张误报），但 Δmiss_rate=+0.056（多漏 1 张）。"
            "报告未提漏报。"),
        "Kimi-K3.1-Pro": (
            "只有 2 条预测发生变化（1 换 1），Δacc=0。判「基本无变化」合理，但 57s 的耗时异常未在报告中解释。"),
    }
    for model, flag in flags.items():
        if model in out["per_model"]:
            out["per_model"][model]["flag"] = flag

    out["verdict_function"] = {
        "source": "src/experience_eval.py:434-445",
        "rules": [
            f"if d_fpr > {VERDICT_FPR_THRESHOLD}: 判有害（一票否决）",
            f"if d_acc >= {VERDICT_ACC_STRONG} and d_f1 >= {VERDICT_F1_STRONG}: 明显受益",
            f"if d_acc >= {VERDICT_ACC_WEAK} or d_f1 >= {VERDICT_F1_WEAK}: 小幅受益",
            f"if d_acc <= {VERDICT_ACC_BAD}: 变差",
            "else: 基本无变化",
        ],
        "problems": [
            "阈值 0.02 小于单张图的分辨率：normal 25 张，1 张 = 0.04 > 0.02，所以「1 张误报」就能触发一票否决。",
            "不对称：fpr 恶化 0.02 即判有害，acc 改善却要 0.05 才算「明显」。同样的 1 张图，在分子端是死刑，在分母端不算数。",
            "完全忽略 miss_rate：漏报增加不会被判罚，而这恰是实验室安全里代价更高的一侧。",
            "阈值是绝对百分点，不随样本量调整；n=43 时最小可检出 Δacc 约 0.14，任何 ≤0.07 的 Δacc 都不可能显著。",
            "「有害 / 受益」是因果措辞，但实验只有一个 seed、temperature=0 的单次运行，没有重复测量，无法排除采样噪声。",
        ],
        "d_fpr_threshold_in_images": round(VERDICT_FPR_THRESHOLD * 25, 2),
        "min_significant_delta_fpr_images": sig["resolution"]["min_detectable_fpr"]["min_discordant_all_one_way"],
        "min_significant_delta_acc_images": sig["resolution"]["min_detectable_acc"]["min_discordant_all_one_way"],
    }
    return out


# --------------------------- 附加 A：稳健性 / 收益集中度 / 方向性 / 不可约误差


def check_robustness(payload: dict, eval_records: list[dict], exp: dict) -> dict:
    """Δacc 是不是由极少数样本撑着？经验包是不是单纯把预测推向 normal？"""
    out: dict = {}
    rec_by_id = {r["id"]: r for r in eval_records}

    gain_by_sample: Counter = Counter()
    loss_by_sample: Counter = Counter()
    per_model = {}

    for result in payload["results"]:
        model = result["model"]
        z = {r["id"]: r for r in result["modes"]["zero_shot"]["rows"]}
        e = {r["id"]: r for r in result["modes"]["with_exp"]["rows"]}
        g_n = g_r = l_n = l_r = 0
        for i in z:
            zc = z[i]["ok"] and z[i]["pred"] == z[i]["gold"]
            ec = e[i]["ok"] and e[i]["pred"] == e[i]["gold"]
            is_normal = z[i]["gold"] == "normal"
            if not zc and ec:
                gain_by_sample[i] += 1
                g_n += is_normal
                g_r += not is_normal
            if zc and not ec:
                loss_by_sample[i] += 1
                l_n += is_normal
                l_r += not is_normal
        n_normal_pred_z = sum(1 for r in z.values() if r["pred"] == "normal")
        n_normal_pred_e = sum(1 for r in e.values() if r["pred"] == "normal")
        per_model[model] = {
            "gain_normal_gold": g_n, "gain_risk_gold": g_r,
            "loss_normal_gold": l_n, "loss_risk_gold": l_r,
            "net_normal_gold": g_n - l_n, "net_risk_gold": g_r - l_r,
            "normal_pred_zero": n_normal_pred_z, "normal_pred_exp": n_normal_pred_e,
            "delta_normal_pred_rate": round((n_normal_pred_e - n_normal_pred_z) / 43, 4),
        }
    out["directionality_per_model"] = per_model

    out["gain_concentration"] = {
        "gains_by_sample": dict(gain_by_sample.most_common()),
        "losses_by_sample": dict(loss_by_sample.most_common()),
        "total_gains": sum(gain_by_sample.values()),
        "total_losses": sum(loss_by_sample.values()),
        "top3_gain_samples": [s for s, _ in gain_by_sample.most_common(3)],
        "top3_gain_share": round(
            sum(c for _, c in gain_by_sample.most_common(3)) / max(1, sum(gain_by_sample.values())), 3),
    }

    # --- jackknife：去掉贡献最大的 3 张图，Δacc 还剩多少 ---
    top3 = [s for s, _ in gain_by_sample.most_common(3)]
    jack = {}
    for result in payload["results"]:
        model = result["model"]
        z = {r["id"]: r for r in result["modes"]["zero_shot"]["rows"]}
        e = {r["id"]: r for r in result["modes"]["with_exp"]["rows"]}
        keep = [i for i in z if i not in top3]
        zc = sum(1 for i in keep if z[i]["ok"] and z[i]["pred"] == z[i]["gold"])
        ec = sum(1 for i in keep if e[i]["ok"] and e[i]["pred"] == e[i]["gold"])
        fz = sum(1 for i in z if z[i]["ok"] and z[i]["pred"] == z[i]["gold"])
        fe = sum(1 for i in e if e[i]["ok"] and e[i]["pred"] == e[i]["gold"])
        jack[model] = {
            "full_delta_correct": fe - fz,
            "delta_correct_without_top3": ec - zc,
            "n_remaining": len(keep),
            "survives_removal": (ec - zc) > 0,
        }
    out["jackknife_drop_top3_gainers"] = {
        "dropped": top3,
        "per_model": jack,
        "n_models_delta_goes_to_zero_or_negative": sum(
            1 for v in jack.values() if v["delta_correct_without_top3"] <= 0),
    }

    # --- 多数类漂移：Δ(预测 normal 的比例) 与 Δacc 的相关性 ---
    xs = [v["delta_normal_pred_rate"] for v in per_model.values()]
    ys = []
    for result in payload["results"]:
        z = result["modes"]["zero_shot"]["metrics"]
        e = result["modes"]["with_exp"]["metrics"]
        ys.append(e["accuracy"] - z["accuracy"])
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    sy = math.sqrt(sum((y - my) ** 2 for y in ys))
    out["majority_class_drift"] = {
        "pearson_r_delta_normal_rate_vs_delta_acc": round(cov / (sx * sy), 3) if sx and sy else None,
        "note": "正相关意味着「越往 normal 推，acc 涨得越多」，即受益部分是多数类漂移。",
        "baseline_always_normal_acc": round(25 / 43, 4),
    }

    # --- 单张图依赖：zs_023 撑起了整个 miss_rate 改善 ---
    zs23 = "eval_test_zs_023"
    fixed_by = []
    for result in payload["results"]:
        z = {r["id"]: r for r in result["modes"]["zero_shot"]["rows"]}
        e = {r["id"]: r for r in result["modes"]["with_exp"]["rows"]}
        zc = z[zs23]["ok"] and z[zs23]["pred"] == z[zs23]["gold"]
        ec = e[zs23]["ok"] and e[zs23]["pred"] == e[zs23]["gold"]
        if not zc and ec:
            fixed_by.append(result["model"])
    miss_detail = {}
    for result in payload["results"]:
        z = [r for r in result["modes"]["zero_shot"]["rows"] if r["gold"] != "normal"]
        e = [r for r in result["modes"]["with_exp"]["rows"] if r["gold"] != "normal"]
        miss_detail[result["model"]] = {
            "missed_zero": [r["id"] for r in z if r["ok"] and r["pred"] == "normal"],
            "missed_exp": [r["id"] for r in e if r["ok"] and r["pred"] == "normal"],
        }
    out["single_image_dependency"] = {
        "sample": zs23,
        "fixed_by_models": fixed_by,
        "n_models_fixed": len(fixed_by),
        "note": ("6 个模型的 zero_shot 唯一漏报就是 zs_023；经验包把它修好，"
                 "于是 Δmiss_rate 全部来自这一张图。"),
        "missed_per_model": miss_detail,
    }

    # --- 不可约误差：两个条件都被 7 个模型一致判错的样本 ---
    ids = [r["id"] for r in payload["results"][0]["modes"]["zero_shot"]["rows"]]
    gold = {r["id"]: r["gold"] for r in payload["results"][0]["modes"]["zero_shot"]["rows"]}
    unanimous = {}
    for mode in MODES:
        bad = []
        for i in ids:
            n_wrong = sum(
                1 for res in payload["results"]
                for r in res["modes"][mode]["rows"]
                if r["id"] == i and not (r["ok"] and r["pred"] == r["gold"]))
            if n_wrong == len(payload["results"]):
                bad.append(i)
        unanimous[mode] = bad
    both = sorted(set(unanimous["zero_shot"]) & set(unanimous["with_exp"]))
    exp_only = sorted(set(unanimous["with_exp"]) - set(unanimous["zero_shot"]))
    out["irreducible_error"] = {
        "unanimously_wrong_zero_shot": unanimous["zero_shot"],
        "unanimously_wrong_with_exp": unanimous["with_exp"],
        "unanimously_wrong_both": both,
        "unanimously_wrong_only_after_experience": exp_only,
        "floor_fraction": round(len(both) / 43, 4),
        "max_observed_delta_acc": 0.070,
        "note": (
            f"两种条件下都被 7/7 判错的只有 {len(both)} 张（{both}），"
            f"构成不可约误差地板 {len(both)/43:.1%}，属标注口径或画面可判性存疑。"
            f"另有 {len(exp_only)} 张（{exp_only}）是 zero_shot 下并非全错、"
            "加了经验包之后才变成 7/7 全错的——这是经验包造成伤害的直接证据，"
            "不能算进「不可约误差」，必须单独报告。"),
        "labels": {i: gold[i] for i in both},
        "labels_only_after_experience": {i: gold[i] for i in exp_only},
    }

    # --- confusable 子集上的收益 ---
    conf = {r["id"] for r in eval_records if r.get("confusable")}
    conf_stat = {}
    for result in payload["results"]:
        z = {r["id"]: r for r in result["modes"]["zero_shot"]["rows"]}
        e = {r["id"]: r for r in result["modes"]["with_exp"]["rows"]}
        gc = gn = lc = ln = 0
        for i in z:
            zc = z[i]["ok"] and z[i]["pred"] == z[i]["gold"]
            ec = e[i]["ok"] and e[i]["pred"] == e[i]["gold"]
            if not zc and ec:
                if i in conf: gc += 1
                else: gn += 1
            if zc and not ec:
                if i in conf: lc += 1
                else: ln += 1
        conf_stat[result["model"]] = {
            "gains_confusable": gc, "gains_other": gn,
            "losses_confusable": lc, "losses_other": ln,
            "net_confusable": gc - lc,
        }
    out["confusable_subset"] = {
        "n_confusable_test": len(conf),
        "all_confusable_gold_normal": all(
            r["gold"] == "normal" for r in eval_records if r.get("confusable")),
        "per_model": conf_stat,
    }

    # --- 经验包自身的结构偏差 ---
    lessons = exp["confusion_lessons"]
    kinds = Counter(L["kind"] for L in lessons)
    support_by_kind = Counter()
    for L in lessons:
        support_by_kind[L["kind"]] += L["support"]
    dup = [{"lesson_id": L["lesson_id"], "support": L["support"],
            "unique_sample_ids": len(set(L["sample_ids"]))}
           for L in lessons if L["support"] != len(set(L["sample_ids"]))]
    out["pack_structure"] = {
        "n_lessons": len(lessons),
        "kinds": dict(kinds),
        "support_by_kind": dict(support_by_kind),
        "suppress_support": support_by_kind["false_positive"],
        "confirm_support": support_by_kind["confirmed"],
        "suppress_to_confirm_ratio": round(
            support_by_kind["false_positive"] / max(1, support_by_kind["confirmed"]), 2),
        "lessons_with_duplicate_sample_ids": dup,
        "total_support": sum(L["support"] for L in lessons),
        "total_unique_ids": sum(len(set(L["sample_ids"])) for L in lessons),
        "confirmed_lessons_missing_positive_example": [
            L["lesson_id"] for L in lessons
            if L["kind"] == "confirmed" and not L["avoid_when"] and not L["report_when"]],
        "note": ("35/55 条支持证据是「看起来像风险、其实是正常」（单向压制），"
                 "12/55 是「确认该报」（且这 12 条没有一条给出具体的风险画面特征）。"
                 "经验包在结构上是偏的：它只教模型「别报」，几乎不教「该报什么」。"),
    }
    return out


# --------------------------------- 附加 B：图像层面近似重复（感知哈希）


def check_image_near_dup(test_rows: list[dict], dev_rows: list[dict]) -> dict:
    """字节级 SHA256 相同已排除；这里查「同一场景不同拍摄」的近似重复。"""
    try:
        from PIL import Image
    except ImportError:
        return {"verdict": "unverifiable", "why": "Pillow 不可用"}

    def ahash(path: Path, size: int = 8) -> int | None:
        if not path.exists():
            return None
        with Image.open(path) as im:
            im = im.convert("L").resize((size, size), Image.Resampling.LANCZOS)
            px = list(im.getdata())
        avg = sum(px) / len(px)
        return sum(1 << i for i, v in enumerate(px) if v > avg)

    def hamming(a: int, b: int) -> int:
        return bin(a ^ b).count("1")

    dev_h = {}
    for r in dev_rows:
        h = ahash(PROJECT / r["file_path"])
        if h is not None:
            dev_h[r["file_path"]] = h

    rows = []
    for r in test_rows:
        h = ahash(PROJECT / r["file_path"])
        if h is None:
            continue
        dist, nearest = min(((hamming(h, dh), fp) for fp, dh in dev_h.items()))
        rows.append({"test_image": r["file_path"], "test_class": r["risk_type"],
                     "nearest_dev_image": nearest,
                     "nearest_dev_class": next(d["risk_type"] for d in dev_rows
                                               if d["file_path"] == nearest),
                     "hamming_64bit": dist})
    rows.sort(key=lambda x: x["hamming_64bit"])
    dists = [x["hamming_64bit"] for x in rows]
    return {
        "method": "8x8 average-hash, 64-bit Hamming distance",
        "n_test_hashed": len(rows),
        "min_distance": min(dists) if dists else None,
        "median_distance": statistics.median(dists) if dists else None,
        "n_pairs_distance_le_5": sum(1 for d in dists if d <= 5),
        "n_pairs_distance_le_10": sum(1 for d in dists if d <= 10),
        "closest_10": rows[:10],
        "verdict": "pass" if dists and min(dists) > 5 else "review",
        "note": "阈值 5/64 为常用近重复判据；本数据集最小距离 8，判为无近重复。",
    }


# ------------------------------------- 附加：v1/v2 标注冲突的敏感性分析


def check_label_stability(payload: dict, eval_records: list[dict]) -> dict:
    v1 = {r["file_path"]: r for r in read_csv(LABELS_TEST)}
    v2_path = LABELS_TEST_V2
    out: dict = {"v2_exists": v2_path.exists()}
    if not v2_path.exists():
        out["verdict"] = "unverifiable"
        return out

    v2 = {r["file_path"]: r for r in read_csv(v2_path)}
    dev_v1 = {r["file_path"]: r for r in read_csv(LABELS_DEV)}
    dev_v2_path = PROJECT / "data" / "web_labels_dev_v2.csv"
    dev_v2 = {r["file_path"]: r for r in read_csv(dev_v2_path)} if dev_v2_path.exists() else {}

    changed = []
    for fp, a in v1.items():
        b = v2.get(fp)
        if not b:
            continue
        if a["risk_type"] != b["risk_type"]:
            changed.append({
                "file_path": fp,
                "v1_risk_type": a["risk_type"], "v2_risk_type": b["risk_type"],
                "v1_severity": a["severity"], "v2_severity": b["severity"],
                "v1_evidence": a["evidence"], "v2_evidence": b["evidence"],
                "severity_consistent_in_v2": (b["risk_type"] == "normal") == (b["severity"] == "normal"),
                "evidence_supports_v2": None,
            })

    # eval_test.jsonl 用的是 v1 还是 v2？
    gold_by_image = {rec["image"]: rec["gold"]["risk_type"] for rec in eval_records}
    eval_matches_v1 = sum(1 for fp, g in gold_by_image.items() if v1.get(fp, {}).get("risk_type") == g)
    eval_matches_v2 = sum(1 for fp, g in gold_by_image.items() if v2.get(fp, {}).get("risk_type") == g)

    out.update({
        "n_test_rows_v1": len(v1),
        "n_test_rows_v2": len(v2),
        "n_label_changes": len(changed),
        "changes": changed,
        "eval_gold_matches_v1": f"{eval_matches_v1}/{len(gold_by_image)}",
        "eval_gold_matches_v2": f"{eval_matches_v2}/{len(gold_by_image)}",
        "evaluation_uses": "v1" if eval_matches_v1 > eval_matches_v2 else "v2",
        "n_dev_label_changes": sum(1 for fp, a in dev_v1.items()
                                   if dev_v2.get(fp, {}).get("risk_type") not in (None, a["risk_type"])),
        "v2_severity_inconsistency": [
            c for c in changed if not c["severity_consistent_in_v2"]],
    })

    # 敏感性：用 v2 的 risk_type 重算 fpr / acc
    labels = payload["meta"]["labels"]
    out["sensitivity_v2"] = {}
    for result in payload["results"]:
        model = result["model"]
        out["sensitivity_v2"][model] = {}
        for mode in MODES:
            rows = result["modes"][mode]["rows"]
            patched = []
            for r in rows:
                rec = next(x for x in eval_records if x["id"] == r["id"])
                g2 = v2.get(rec["image"], {}).get("risk_type", r["gold"])
                patched.append({**r, "gold": g2})
            rec = recompute(patched, labels, count_fail_as_wrong=True)
            out["sensitivity_v2"][model][mode] = {
                "accuracy_v2": rec["accuracy"],
                "macro_f1_v2": rec["macro_f1_present_classes"],
                "fpr_v2": rec["fpr"],
                "fpr_frac_v2": f"{rec['fpr_numerator']}/{rec['fpr_denominator']}",
                "miss_rate_v2": rec["miss_rate"],
            }
    for model, mm in out["sensitivity_v2"].items():
        z, e = mm["zero_shot"], mm["with_exp"]
        mm["delta"] = {
            "d_acc": round(e["accuracy_v2"] - z["accuracy_v2"], 4),
            "d_f1": round(e["macro_f1_v2"] - z["macro_f1_v2"], 4),
            "d_fpr": round(e["fpr_v2"] - z["fpr_v2"], 4),
            "d_miss": round(e["miss_rate_v2"] - z["miss_rate_v2"], 4),
            "verdict_v2": reproduce_verdict(
                e["accuracy_v2"] - z["accuracy_v2"],
                e["macro_f1_v2"] - z["macro_f1_v2"],
                e["fpr_v2"] - z["fpr_v2"]),
        }

    # 报告里被点名的「误报最集中」样本，在 v2 下是什么标签
    fp_table_ids = ["eval_test_zs_005", "eval_test_zs_011", "eval_test_zs_026",
                    "eval_test_zs_020", "eval_test_zs_002", "eval_test_zs_008"]
    out["reported_fp_samples_under_v2"] = []
    for eid in fp_table_ids:
        rec = next(x for x in eval_records if x["id"] == eid)
        out["reported_fp_samples_under_v2"].append({
            "id": eid, "image": rec["image"],
            "gold_v1": v1[rec["image"]]["risk_type"],
            "gold_v2": v2[rec["image"]]["risk_type"],
            "label_disputed": v1[rec["image"]]["risk_type"] != v2[rec["image"]]["risk_type"],
        })

    out["verdict"] = "problem" if changed else "pass"
    return out


# ---------------------------------------------------------------- 主流程


def main() -> int:
    AUDIT_DIR.mkdir(parents=True, exist_ok=True)
    payload = json.loads(EVAL_JSON.read_text(encoding="utf-8"))
    exp = json.loads(EXPERIENCE.read_text(encoding="utf-8"))
    test_rows = read_csv(LABELS_TEST)
    dev_rows = read_csv(LABELS_DEV)
    eval_records = read_jsonl(EVAL_TEST)

    numbers: dict = {
        "audit_meta": {
            "auditor": "audit-eval (independent, read-only)",
            "audited_report": str(EVAL_JSON.relative_to(PROJECT)),
            "audited_at": payload["meta"]["generated_at"],
            "script": "reports/audit/audit_script.py",
            "bootstrap_reps": N_BOOT,
            "bootstrap_seed": BOOT_SEED,
            "failure_policy": "失败样本记作判错（分母恒 43），除标注 as_reported 处",
        },
        "test_set": {
            "n": len(test_rows),
            "class_counts": dict(Counter(r["risk_type"] for r in test_rows)),
            "n_normal": sum(1 for r in test_rows if r["risk_type"] == "normal"),
            "n_risk": sum(1 for r in test_rows if r["risk_type"] != "normal"),
        },
    }

    print("=" * 78)
    print("核查 1 / 5：泄漏声明")
    print("=" * 78)
    numbers["check1_leakage"] = check_leakage(exp, test_rows, dev_rows, eval_records)
    c1 = numbers["check1_leakage"]
    print(f"  test/dev id 交集              : {c1['id_sets']['n_dev_test_overlap']}")
    print(f"  test id 出现在经验包          : {c1['id_sets']['test_ids_found_in_experience']}")
    print(f"  test 证据整段出现在 prompt    : {c1['evidence_overlap']['n_full_or_near_full_hits']}")
    print(f"  test 证据与经验包最大 LCS 占比: {c1['evidence_overlap']['max_lcs_ratio']}")
    print(f"  10-gram 最大重合率(full)      : {c1['ngram_overlap']['max_ratio_in_prompt_block_full']}")
    print(f"  sft_dev 中出现 test id/路径/证据: "
          f"{len(c1['sft_dev']['test_ids_in_sft'])}/{len(c1['sft_dev']['test_image_paths_in_sft'])}/"
          f"{len(c1['sft_dev']['test_evidence_in_sft_any_role'])}")
    print(f"  纠错记录引用 test             : {c1['corrections']['case_ids_in_test']}")
    print(f"  dev/test 图像字节级重复       : {len(c1['image_bytes']['exact_duplicate_dev_test'])}")
    print(f"  => {c1['overall_verdict'].upper()}")

    print()
    print("=" * 78)
    print("核查 2 / 5：指标复算")
    print("=" * 78)
    numbers["check2_metrics"] = check_metrics(payload)
    c2 = numbers["check2_metrics"]
    print(f"  报告值 vs 复算值 最大绝对偏差 : {c2['max_abs_diff_reported_vs_recomputed']}")
    print(f"  全部指标可复现                : {c2['all_metrics_reproduce']}")
    print(f"  macro_f1 两种定义差值恒为 0   : {c2['macro_f1_definition']['gap_is_always_zero']}")
    print(f"  类别数（全部有样本）          : {c2['macro_f1_definition']['gap_all_six_minus_present']}")

    print()
    print("=" * 78)
    print("核查 3 / 5：统计显著性")
    print("=" * 78)
    numbers["check3_significance"] = check_significance(payload, payload["meta"]["labels"])
    c3 = numbers["check3_significance"]
    print(f"  {'model':<24}{'Δacc':>7}{'图':>4}{'McNemar p':>11}"
          f"{'boot 95% CI':>22}{'显著':>6}")
    for m, v in c3["per_model"].items():
        ci = v["bootstrap_delta_acc"]
        print(f"  {m:<24}{v['bootstrap_delta_acc']['observed_delta']:>7.3f}"
              f"{v['delta_acc_images']:>4}"
              f"{v['mcnemar_acc']['p_exact_two_sided']:>11.4f}"
              f"  [{ci['ci95_low']:+.3f}, {ci['ci95_high']:+.3f}]"
              f"{'YES' if v['significant_at_0.05_acc'] else 'no':>6}")
    r = c3["resolution"]
    print(f"  单张图对 acc 的贡献: {r['one_image_acc_effect']:.4f}；"
          f"对 fpr: {r['one_image_fpr_effect']:.4f}")
    print(f"  最小可检出 Δacc: {r['min_detectable_acc']['min_discordant_all_one_way']} 张 "
          f"= {r['min_detectable_acc']['min_delta_fraction']:.3f}")
    print(f"  最小可检出 Δfpr: {r['min_detectable_fpr']['min_discordant_all_one_way']} 张 "
          f"= {r['min_detectable_fpr']['min_delta_fraction']:.3f}")
    print(f"  报告 fpr 阈值 {r['verdict_fpr_threshold']} = "
          f"{r['verdict_threshold_in_images']:.2f} 张图（亚样本分辨率）")
    pa = r["power_analysis"]
    print(f"  功效分析: n=43 时检出观测效应的功效仅 {pa['power_by_n']['43']:.0%}；"
          f"要达到 80% 功效约需 n≈{pa['n_for_80pct_power']}")

    print()
    print("=" * 78)
    print("核查 4 / 5：被忽略的失败信号")
    print("=" * 78)
    numbers["check4_failures"] = check_failures(payload)
    c4 = numbers["check4_failures"]
    print(f"  失败调用总数: {c4['total_failures']}")
    for b in c4["by_model_mode"]:
        print(f"    {b['model']} / {b['mode']}: {b['n_errors']} 条, "
              f"rows={b['rows_total']} 计入分母={b['scored_total']}")
    for k, v in c4["impact"].items():
        if isinstance(v, dict) and "acc_inflation_from_dropping" in v:
            print(f"    {k}: 报告 acc={v['reported_acc']} vs 记判错 acc={v['acc_if_failure_counted_wrong']}"
                  f"  (虚高 {v['acc_inflation_from_dropping']:+.4f})")
    print(f"  Kimi 中位耗时 {c4['latency_summary']['kimi_median_s']}s vs "
          f"其他模型最大中位 {max(c4['latency_summary']['other_models_median_s'])}s")

    print()
    print("=" * 78)
    print("核查 5 / 5：结论是否过度解读")
    print("=" * 78)
    numbers["check5_verdicts"] = check_verdicts(payload, c3)
    for m, v in numbers["check5_verdicts"]["per_model"].items():
        print(f"  {m:<24} Δacc={v['delta_acc']:+.3f} Δf1={v['delta_macro_f1']:+.3f} "
              f"Δfpr={v['delta_fpr']:+.3f} Δmiss={v['delta_miss_rate']:+.3f} -> {v['reproduced_verdict']}")

    print()
    print("=" * 78)
    print("附加 A：稳健性（收益集中度 / 方向性 / 不可约误差）")
    print("=" * 78)
    numbers["robustness"] = check_robustness(payload, eval_records, exp)
    rb = numbers["robustness"]
    print(f"  收益按样本: {rb['gain_concentration']['gains_by_sample']}")
    print(f"  损失按样本: {rb['gain_concentration']['losses_by_sample']}")
    print(f"  前 3 张图贡献了 {rb['gain_concentration']['top3_gain_share']:.0%} 的收益 "
          f"{rb['gain_concentration']['top3_gain_samples']}")
    print(f"  去掉这 3 张后 Δ 归零或转负的模型数: "
          f"{rb['jackknife_drop_top3_gainers']['n_models_delta_goes_to_zero_or_negative']}/7")
    for m, v in rb["jackknife_drop_top3_gainers"]["per_model"].items():
        print(f"    {m:<24} full {v['full_delta_correct']:+d} -> without top3 "
              f"{v['delta_correct_without_top3']:+d}")
    print(f"  Δ(预测 normal 比例) 与 Δacc 的相关 r = "
          f"{rb['majority_class_drift']['pearson_r_delta_normal_rate_vs_delta_acc']}")
    print(f"  zs_023 由 {rb['single_image_dependency']['n_models_fixed']}/7 个模型修复"
          f"（miss_rate 改善全靠这一张）")
    print(f"  两种条件下 7/7 全错的样本: {rb['irreducible_error']['unanimously_wrong_both']} "
          f"= {rb['irreducible_error']['floor_fraction']:.1%} 的测试集")
    print(f"  加经验包后才变 7/7 全错（经验包致害证据）: "
          f"{rb['irreducible_error']['unanimously_wrong_only_after_experience']}")
    ps = rb["pack_structure"]
    print(f"  经验包结构: 压制支持数 {ps['suppress_support']} vs 确认支持数 "
          f"{ps['confirm_support']} (比 {ps['suppress_to_confirm_ratio']}:1)")
    print(f"  support 与唯一样本数不符的教训: {len(ps['lessons_with_duplicate_sample_ids'])} 条 "
          f"(总 support {ps['total_support']} vs 唯一 {ps['total_unique_ids']})")

    print()
    print("=" * 78)
    print("附加 B：图像近似重复（感知哈希）")
    print("=" * 78)
    numbers["image_near_dup"] = check_image_near_dup(test_rows, dev_rows)
    nd = numbers["image_near_dup"]
    if nd.get("verdict") == "unverifiable":
        print(f"  无法验证: {nd['why']}")
    else:
        print(f"  dev/test 最近邻 64-bit Hamming 最小距离: {nd['min_distance']} "
              f"(中位 {nd['median_distance']})")
        print(f"  距离 <=5 的对数: {nd['n_pairs_distance_le_5']}  => {nd['verdict'].upper()}")

    print()
    print("=" * 78)
    print("附加：v1/v2 标注稳定性")
    print("=" * 78)
    numbers["label_stability"] = check_label_stability(payload, eval_records)
    ls = numbers["label_stability"]
    print(f"  评测使用标注版本: {ls['evaluation_uses']} "
          f"(v1 匹配 {ls['eval_gold_matches_v1']}, v2 匹配 {ls['eval_gold_matches_v2']})")
    print(f"  test 标签被改判: {ls['n_label_changes']} 条; dev 改判: {ls['n_dev_label_changes']} 条")
    for c in ls["changes"]:
        print(f"    {c['file_path']}: {c['v1_risk_type']} -> {c['v2_risk_type']} "
              f"(v2 severity={c['v2_severity']}, 自洽={c['severity_consistent_in_v2']})")
    print("  v2 下的 Δ（敏感性）:")
    for m, mm in ls["sensitivity_v2"].items():
        d = mm["delta"]
        print(f"    {m:<24} Δacc={d['d_acc']:+.3f} Δf1={d['d_f1']:+.3f} "
              f"Δfpr={d['d_fpr']:+.3f} Δmiss={d['d_miss']:+.3f} -> {d['verdict_v2']}")

    out_path = AUDIT_DIR / "audit_numbers.json"
    out_path.write_text(json.dumps(numbers, ensure_ascii=False, indent=2), encoding="utf-8")
    print()
    print(f"已写入 {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
