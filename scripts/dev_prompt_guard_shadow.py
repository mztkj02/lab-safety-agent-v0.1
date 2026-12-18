"""task-52：真实非盲 dev 小规模 FPR/解析 shadow —— 原样复用 task-48 B1f 提示词跑 8 张真实 dev 图。

PROMPT_B1F 直接 import 自 scripts/prompt_ab_compact_bb_evidence_f_pilot.py（与 task-48 存档 b1f_prompt 逐字比对证明未改写）：
紧凑单行 facts（inv 数组 id/region/category/bb/flags/label/ev/conf + cls 7 类、ev 须对标签/热源/材质写可见依据、candidate
绑 :oX）。chat/completions、glm-4v-flash、temp0、base64、json_object、**不发 max_tokens**（默认 1024 上限）、timeout90，仅
HTTP400 降级再发一次并计数；不打印/不落盘 Key。严格非盲（禁 blind_v1）：4 张 real_ehs_clear_verified dev 正例 + 4 张
normal30 正常对照（各取 dev 报告 input_path；参考=报告 confirmed + labels csv（非金标）/ normal）。每条真实输出即时喂
src/facts_v2_guard.guard_facts_response 只读回放。预算 8 逻辑调用/≤12 HTTP。用法 dry（0 调用核对）/ run（8 调用）/ replay
（0 调用：用 _work 已存真实输出重算派生字段与报告，不新增 HTTP）。**方向性 shadow：非验收、非准确率、不据此改主线。**
"""
import base64, hashlib, json, mimetypes, subprocess, sys, time, urllib.error, urllib.request
from datetime import datetime, timezone; from pathlib import Path
PROJECT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
for sub in ("src", "scripts"):
    sys.path.insert(0, str(PROJECT / sub))
from llm import extract_json, load_llm_settings, public_llm_settings  # noqa: E402
from facts_v2_guard import guard_facts_response  # noqa: E402  团队增强版，只读调用
from prompt_ab_compact_bb_evidence_f_pilot import PROMPT_B1F, RISK_TYPES  # noqa: E402  同一提示词对象
FUS, RP = PROJECT / "reports" / "fusion", PROJECT / "reports" / "risk_parallel"
WORK, OUT_JSON, OUT_MD, PILOT = (FUS / "dev_prompt_guard_shadow_work", FUS / "dev_prompt_guard_shadow.json",
                                 FUS / "dev_prompt_guard_shadow.md", FUS / "prompt_ab_compact_bb_evidence_f_pilot.json")
REV_DIR, NRM_DIR = RP / "real_ehs_clear_verified_final2" / "multi", RP / "normal30_secondopinion" / "multi"
REV_LBL, NRM_LBL = RP / "real_ehs_clear_verified_labels.csv", RP / "normal30_secondopinion_labels.csv"
HTTP_BUDGET, TIMEOUT_S, EV_MAX = 12, 90, 24
POS = ["ehs_003_nefu_20240914_p03_004", "ehs_028_nefu_20250929_p03_003", "ehs_014_nefu_20240914_p04_018", "ehs_044_bucea_2025_p06_022"]
POS_ALT = ["ehs_035_shu_2023_06_p04_005", "ehs_036_shu_2023_06_p04_006", "ehs_005_nefu_20240914_p03_007", "ehs_015_nefu_20240914_p04_019"]
NRM = ["commons_006", "commons_016", "commons_021", "commons_042"]        # 前两张主线历史曾 confirmed（FP 易发），后两张干净
NRM_ALT = ["commons_011", "commons_005", "commons_031", "commons_035"]
GUARD_KEYS = ("evidence_property_mismatch evidence_missing candidate_weak_evidence dangling_object_ids invalid_bbox "
              "region_offlist category_offlist flags_offlist label_offlist confidence_offanchor state_offlist "
              "missing_class_check extra_class_check conclusion_field_leak empty_inventory_checked_not_found").split()
SETTINGS, HTTP_LOG = load_llm_settings(), []
J = lambda x: json.dumps(x, ensure_ascii=False)
def csv_refs(path):
    rows = [x.split(",") for x in (path.read_text(encoding="utf-8-sig").splitlines() if path.exists() else [])[1:]]
    return {k: sorted({c[3] for c in rows if len(c) > 3 and c[0] == k}) for k in {c[0] for c in rows if len(c) > 3}}

def build_samples():
    """严格非盲：从 dev 报告读 input_path 并核实存在；路径失效则用同组后备顺序替换并记录。"""
    samples, subs = [], {"positive": [], "normal": []}
    for group, rdir, prim, alt, refs in (("positive", REV_DIR, POS, POS_ALT, csv_refs(REV_LBL)),
                                        ("normal", NRM_DIR, NRM, NRM_ALT, csv_refs(NRM_LBL))):
        for want in prim + alt:
            if sum(1 for x in samples if x["group"] == group) == 4:
                break
            rep, d = rdir / f"{want}_report.json", {}
            try: d = json.loads(rep.read_text(encoding="utf-8")) if rep.exists() else {}
            except (OSError, ValueError): d = {}
            img = Path(d.get("input_path") or "")
            if not img.exists():
                subs[group].append({"skipped": want, "reason": "missing_report_or_image"}); continue
            conf = sorted({f.get("risk_type") for f in (d.get("findings") or []) if f.get("status") == "confirmed"})
            samples.append({"sample_id": want, "group": group, "report": str(rep.relative_to(PROJECT)),
                            "image_path": str(img), "image_kb": round(img.stat().st_size / 1024, 1),
                            "prior_mainline_confirmed": conf, "labels_csv_ref": refs.get(want, []),
                            "ref": refs.get(want, ["normal"]) if group == "normal" else sorted(set(conf) | set(refs.get(want, []))),
                            "substituted": want not in prim})
    return samples, subs

def one_http(sample_id, image_path):
    """单发 chat/completions；不发 max_tokens。仅 HTTP400 降级 response_format 再发一次并计数。"""
    if len(HTTP_LOG) >= HTTP_BUDGET: return {"attempts": 0, "ok": False, "error": "skipped_http_budget"}
    mime = mimetypes.guess_type(image_path.name)[0] or "image/jpeg"
    b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
    payload = {"model": SETTINGS["model"], "temperature": 0, "response_format": {"type": "json_object"},
               "messages": [{"role": "user", "content": [{"type": "text", "text": PROMPT_B1F},
                             {"type": "image_url", "image_url": {"url": b64 if SETTINGS["image_format"] == "base64"
                                                                  else f"data:{mime};base64,{b64}"}}]}]}
    endpoint = SETTINGS["base_url"].rstrip("/") + "/chat/completions"
    rec = {"tag": sample_id, "attempts": 0, "status": None, "error": None, "ok": False, "sent_max_tokens": False}
    dbg = lambda b: next((t for t in [b.decode("utf-8", "ignore")[:200]]), "")   # 网关常 GBK：ignore 解码只取可读部分
    t0 = time.time()
    for drop_fmt in (True, False):
        if not drop_fmt: payload.pop("response_format", None); rec["downgraded_response_format"] = True
        req = urllib.request.Request(endpoint, data=json.dumps(payload).encode("utf-8"), method="POST",
                                     headers={"Authorization": f"Bearer {SETTINGS['api_key']}",
                                              "Content-Type": "application/json"})
        rec["attempts"] += 1; HTTP_LOG.append(rec)
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            ch = (data.get("choices") or [{}])[0]
            rec.update(status=200, content=(ch.get("message") or {}).get("content") or "", ok=True,
                       finish_reason=ch.get("finish_reason"), usage=data.get("usage") or {})
            break
        except urllib.error.HTTPError as err:
            rec["status"], rec["error"] = err.code, f"HTTP {err.code}: {dbg(err.read())}"
            if err.code == 400 and drop_fmt:
                continue
            break
        except Exception as err:  # noqa: BLE001 超时/网络中断计入分母，不重试
            rec["status"], rec["error"] = "transport_error", f"{type(err).__name__}: {err}"[:200]; break
    rec["elapsed_ms"] = int((time.time() - t0) * 1000)
    return rec

def guard_replay(raw, finish_reason):
    """真实输出喂团队 guard（只读回放）；guard 自身异常也如实标，绝不静默、绝不当作无风险。"""
    try:
        g = guard_facts_response(raw, finish_reason=(finish_reason or "stop"), risk_types=RISK_TYPES)
    except Exception as err:  # noqa: BLE001
        return {"status": f"guard_error:{type(err).__name__}", "accepted": False, "needs_human_review": True, "reason": "guard_exception", "risk_candidates": [], "violations": {}, "inv_kept": 0, "cand_weak": [], "dangling": []}
    cc = g.get("class_checks") or {}
    sel = lambda key: sorted(rt for rt, c in cc.items() if isinstance(c, dict) and c.get(key))
    return {"status": g.get("status"), "accepted": bool(g.get("accepted")), "complete": bool(g.get("complete")),
            "needs_human_review": bool(g.get("needs_human_review")), "reason": g.get("reason"),
            "risk_candidates": g.get("risk_candidates") or [], "inv_kept": len(g.get("inventory") or []),
            "violations": {k: int(v) for k, v in (g.get("violations") or {}).items() if int(v) > 0},
            "cand_weak": sel("weak_evidence"), "cand_binding_missing": sel("binding_missing"), "dangling": sel("dangling_object_ids")}

def evaluate(rec, sm):
    raw, bind = rec.get("content") or "", {}
    bb_ok = lambda b: (isinstance(b, list) and len(b) == 4 and all(isinstance(z, (int, float)) and not isinstance(z, bool) for z in b) and 0 <= b[0] < b[2] <= 1 and 0 <= b[1] < b[3] <= 1)
    out = {"sample_id": sm["sample_id"], "group": sm["group"], "reference": sm["ref"],
           "reference_source": {"report": sm["report"], "labels_csv": str((REV_LBL if sm["group"] == "positive" else NRM_LBL).relative_to(PROJECT)),
                                "report_confirmed": sm["prior_mainline_confirmed"], "labels_csv_value": sm["labels_csv_ref"]},
           "image": {"path": sm["image_path"], "kb": sm["image_kb"], "substituted": sm["substituted"]},
           "http_attempts": rec.get("attempts", 0), "http_status": rec.get("status"), "error": rec.get("error"),
           "elapsed_ms": rec.get("elapsed_ms"), "finish_reason": rec.get("finish_reason"), "raw_chars": len(raw),
           "usage": rec.get("usage") or {}, "ok": bool(rec.get("ok")), "json_fence": "```" in raw, "sent_max_tokens": False}
    try: json.loads(raw); out["strict_json"] = True
    except Exception: out["strict_json"] = False  # noqa: BLE001
    parsed = None
    try:
        parsed = extract_json(raw) if raw.strip() else None; out["parse_ok"] = isinstance(parsed, dict) and bool(parsed)
    except Exception as err:  # noqa: BLE001
        out["parse_ok"], out["parse_error"] = False, f"{type(err).__name__}: {err}"[:160]
    out["guard"] = guard_replay(raw, rec.get("finish_reason"))
    inv = [it for it in ((parsed or {}).get("inv") if isinstance((parsed or {}).get("inv"), list) else []) if isinstance(it, dict)]
    ids = {str(it.get("id")) for it in inv}
    ccs = (parsed or {}).get("cls") if isinstance((parsed or {}).get("cls"), dict) else {}
    for rt, val in ccs.items():      # 候选绑定：冒号后的 oX 必须是 inv 中真实存在的 id
        state, _, rest = str(val or "").partition(":")
        if state.strip() == "candidate_objects":
            objs = [o.strip() for o in rest.replace("，", ",").split(",") if o.strip()]
            bind[rt] = {"ids": objs, "legal": bool(objs) and all(o in ids for o in objs)}
    out.update(inventory_n=len(inv), bb_present=sum(1 for it in inv if "bb" in it), bb_legal=sum(1 for it in inv if bb_ok(it.get("bb"))),
               ev_over_len=sum(1 for it in inv if len(str(it.get("ev") or "").strip()) > EV_MAX), cls_ok=set(ccs) == set(RISK_TYPES),
               candidates=sorted(bind), cand_total=len(bind), cand_binding_legal=sum(1 for x in bind.values() if x["legal"]),
               candidate_bindings=bind, label_claim_ids=sorted(str(it.get("id")) for it in inv if it.get("label")))
    out["informational"] = {"hit_ref": bool(set(sm["ref"]) & set(bind)) if sm["group"] == "positive" else None,
                            "extra_not_in_ref": sorted(set(bind) - set(sm["ref"])), "fp_on_normal": bool(bind) if sm["group"] == "normal" else None}
    return out, parsed

def agg(frames):
    gd = dict.fromkeys(GUARD_KEYS, 0)
    for k, cnt in [(k, c) for r in frames for k, c in (r["guard"].get("violations") or {}).items()]:
        gd[k] = gd.get(k, 0) + int(cnt)
    okp = [r for r in frames if r.get("parse_ok")]
    nrm, pos = [r for r in okp if r["group"] == "normal"], [r for r in okp if r["group"] == "positive"]
    inv_tot, bb_tot, bb_leg = sum(r["inventory_n"] for r in okp), sum(r["bb_present"] for r in okp), sum(r["bb_legal"] for r in okp)
    med = lambda xs: sorted(xs)[len(xs) // 2] if xs else None
    u = lambda k: sum(int((r.get("usage") or {}).get(k) or 0) for r in frames if r.get("ok"))
    gd.update(accepted_clean=sum(1 for r in okp if r["guard"].get("status") == "ok" and not r["guard"].get("needs_human_review")),
              needs_human=sum(1 for r in okp if r["guard"].get("needs_human_review")),
              statuses={r["sample_id"]: r["guard"].get("status") for r in frames})
    candn = sum(1 for r in nrm if r["cand_total"])
    return {"frames": len(frames), "http200": sum(1 for r in frames if r.get("http_status") == 200),
            "parse_ok": sum(1 for r in frames if r.get("parse_ok")), "strict_json": sum(1 for r in okp if r["strict_json"]), "cls_ok": sum(1 for r in okp if r["cls_ok"]),
            "truncated": sum(1 for r in frames if r.get("finish_reason") == "length" or r["guard"].get("status") == "truncated"),
            "completion_max": max([int((r.get("usage") or {}).get("completion_tokens") or 0) for r in frames], default=None),
            "elapsed_ms_median": med([r.get("elapsed_ms") or 0 for r in frames]), "elapsed_ms_max": max([r.get("elapsed_ms") or 0 for r in frames], default=None),
            "tokens": {k: u(k) for k in ("prompt_tokens", "completion_tokens", "total_tokens")},
            "inventory_n": {r["sample_id"]: r["inventory_n"] for r in okp},
            "bb": {"objects": inv_tot, "present": bb_tot, "legal": bb_leg, "coverage": round(bb_tot / inv_tot, 3) if inv_tot else None,
                   "legal_of_present": round(bb_leg / bb_tot, 3) if bb_tot else None}, "guard": gd,
            "normal_controls": {"n": len(nrm), "with_candidates": candn, "candidate_rate_frames": round(candn / len(nrm), 3) if nrm else None,
                                "candidates_total": sum(r["cand_total"] for r in nrm), "binding_legal": sum(r["cand_binding_legal"] for r in nrm),
                                "no_label_basis": sum(1 for r in nrm for x in (r["candidate_bindings"] or {}).values() if not set(x["ids"]) & set(r["label_claim_ids"])),
                                "clean_but_candidate": sum(1 for r in nrm if r["cand_total"] and not r["guard"].get("needs_human_review")),
                                "per_image": {r["sample_id"]: {"candidates": r["candidates"], "guard_human": r["guard"].get("needs_human_review"),
                                                               "prior_mainline": r["reference_source"]["report_confirmed"],
                                                               "binding_legal": f"{r['cand_binding_legal']}/{r['cand_total']}"} for r in nrm}},
            "positives": {"n": len(pos), "hit_ref": sum(1 for r in pos if r["informational"]["hit_ref"]),
                          "per_image": {r["sample_id"]: {"ref": r["reference"], "candidates": r["candidates"],
                                                         "extra": r["informational"]["extra_not_in_ref"]} for r in pos}}}

def pilot_compare():
    """零 HTTP：读 task-48 合成 4 图 B1f pilot 存档做对比，并逐字校验提示词一致。"""
    try:
        b = json.loads(PILOT.read_text(encoding="utf-8")); s = b["final_round_summary"]
        return {"task": "task-48 B1f（4 张合成图 pilot）", "prompt_identical": b.get("b1f_prompt") == PROMPT_B1F,
                "parse_ok": f"{s['parse_ok']}/{s['calls']}", "truncated": s.get("truncated_length"), "completion_max": s.get("completion_max"),
                "elapsed_ms_median": s["elapsed_ms_median"], "total_tokens": s["tokens"]["total_tokens"],
                "guard_needs_human": s["guard"].get("needs_human_frames"), "guard_ev_mismatch": s["guard"].get("evidence_property_mismatch"),
                "normal_flagged": f"{s['informational']['normal_flagged']}/{s['informational']['normal_controls']}"}
    except (KeyError, ValueError, OSError): return None

def write_md(rep):
    s, sm, v = rep["summary"], rep["samples"], rep.get("vs_synthetic_pilot_B1f") or {}
    n, gd, pos, NL = s["normal_controls"], s["guard"], s["positives"], chr(10)
    row = lambda r: "| " + " | ".join(str(x) for x in [r["sample_id"], r["group"], "/".join(r["reference"]), r["http_status"],
        "Y" if r.get("parse_ok") else "N", r.get("finish_reason"), (r.get("usage") or {}).get("completion_tokens"), r.get("elapsed_ms"),
        r.get("inventory_n"), f"{r.get('bb_legal')}/{r.get('bb_present')}", ",".join(r["candidates"]) or "—",
        f"{r.get('cand_binding_legal')}/{r.get('cand_total')}", f"{r['guard'].get('status')}/{r['guard'].get('reason')}",
        (",".join(f"{k}x{val}" for k, val in (r["guard"].get("violations") or {}).items()) or "无") +
        (f" weak={','.join(r['guard'].get('cand_weak'))}" if r["guard"].get("cand_weak") else ""),
        "Y" if r["guard"].get("needs_human_review") else "N"]) + " |"
    cmpv = [("parse_ok", v.get("parse_ok"), f"{s['parse_ok']}/{s['frames']}"), ("截断帧", v.get("truncated"), s["truncated"]),
            ("completion 峰值", v.get("completion_max"), s["completion_max"]), ("延迟中位 ms", v.get("elapsed_ms_median"), s["elapsed_ms_median"]),
            ("total tokens", v.get("total_tokens"), s["tokens"]["total_tokens"]), ("guard needs_human", v.get("guard_needs_human"), gd["needs_human"]),
            ("ev mismatch", v.get("guard_ev_mismatch"), gd["evidence_property_mismatch"]), ("正常对照有候选", v.get("normal_flagged"), f"{n['with_candidates']}/{n['n']}")]
    OUT_MD.write_text(f"""# task-52 真实非盲 dev：B1f 提示词 FPR/解析 shadow（8 图）

- {rep['generated_at'][:19]}Z｜{rep['branch_head']['branch']} {rep['branch_head']['head']}｜{rep['backend_masked']['model']} temp0 / json_object / **未发 max_tokens**（服务端默认 1024 上限）/ timeout {rep['timeout_s']}s / base64
- 提示词：{rep['prompt_source']}；{rep['prompt_chars']} 字，sha {rep['prompt_sha256_16']}，与 task-48 存档逐字一致 = **{rep['prompt_identical_to_task48']}**
- Guard：{rep['guard_version']}（每条真实输出实时回放；参考来源逐图见 JSON 的 reference_source）

## 一句话结论
- **解析**：真实 dev **{s['parse_ok']}/{s['frames']} parse_ok**、strict_json {s['strict_json']}/{s['frames']}、截断 **{s['truncated']} 帧**、completion 峰值 {s['completion_max']}、cls 七类齐全 {s['cls_ok']}/{s['frames']} → 紧凑单行形态在真实图上{'未退化（1024 未触顶）' if s['truncated'] == 0 else '**已退化，先修形态再扩样**'}。
- **正常对照**（{n['n']} 张）：有候选 **{n['with_candidates']}/{n['n']}**（帧级候选率 {n['candidate_rate_frames']}）、候选类共 {n['candidates_total']} 个、绑定合法 {n['binding_legal']}/{n['candidates_total']}；{NL.join(f"{k}→{','.join(x['candidates']) or '无'}" for k, x in n['per_image'].items())}。
- **Guard**：needs_human **{gd['needs_human']}/{s['frames']}**、clean accepted {gd['accepted_clean']}/{s['frames']}、ev mismatch {gd['evidence_property_mismatch']}、candidate weak {gd['candidate_weak_evidence']}、missing_class_check {gd['missing_class_check']}、dangling {gd['dangling_object_ids']}；正例命中参考 {pos['hit_ref']}/{pos['n']}（informational 粗比，非准确率）。
- **候选依据机制**：正常对照的候选中 **{n['no_label_basis']} 个绑定的对象没有任何 label 声明**（只是"玻璃器皿盛液/液体残留"就报 reagent_management），其中 **{n['clean_but_candidate']} 张整帧 guard 全清**——ev 措辞门只校验"已声明属性的可见依据"，**不校验候选自身的语义依据**，所以 clean≠没有误报。

## 逐图
| sample | 组 | 参考(非金标) | HTTP | parse | finish | compl | ms | inv | bb合法 | 候选 | 绑定合法 | guard status/reason | violations | human |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
{NL.join(row(r) for r in sm)}

## 与合成 4 图 B1f pilot（task-48）对比
| 指标 | 合成 pilot | 本次真实 dev |
| --- | --- | --- |
{NL.join(f'| {k} | {a} | {b} |' for k, a, b in cmpv)}

## HTTP / tokens / 延迟账
- 逻辑调用 {rep['http']['logical_calls']} / HTTP 尝试 {rep['http']['http_attempts']}（预算 {rep['http']['budget']}）；状态分布 {J(rep['http']['by_status'])}；response_format 降级 {rep['http']['response_format_downgrades']} 次；图片共 {round(sum(x['image']['kb'] for x in sm), 1)} KB（base64 不落盘）。
- tokens：prompt {s['tokens']['prompt_tokens']} / completion {s['tokens']['completion_tokens']} / total {s['tokens']['total_tokens']}；延迟中位 {s['elapsed_ms_median']}ms、最大 {s['elapsed_ms_max']}ms；每图明细见 JSON samples[]。
- bb：对象 {s['bb']['objects']} 个，带框 {s['bb']['present']}（覆盖率 {s['bb']['coverage']}），合法 {s['bb']['legal']}（占带框 {s['bb']['legal_of_present']}）；ev 超长 {sum(r.get('ev_over_len', 0) for r in sm)}；选图替换 {J(rep['substitutions'])}。

## 局限（务必读）
1. **8 图非盲 dev**：图与参考均来自本项目历史 dev 产物，模型可能见过同源内容，不能外推到 blind；未跑 blind_v1、未改 src/config、未提交 git。
2. **样本极小**：4 张正常对照的候选率置信区间很宽，只看方向，**不是 FPR 数字、不是准确率**；参考取 dev 报告 confirmed 结论 + labels csv（备注『图内可验证；来源标签待用户确认』），**非金标**。
3. **口径边界**：除 HTTP400 降级外无重试；guard 只读回放，其 needs_human 含轻微格式违规（region 离表、置信非锚点），不等于模型判错风险。

## 下一步建议
- 扩样：正常对照补到 ≥20 张（同 normal30 非盲 dev 池）才能粗估候选率；正例按 7 类各补 2–3 张覆盖 ppe/bulging/packaging。
- 提示词：若 mismatch 仍高，只改 ev 措辞示范（不动结构与调用参数），并继续逐字存档比对，避免口径漂移。
- 停止条件：若真实 dev 上出现截断或全帧 needs_human，先修形态再谈扩样；任何 blind_v1 结论需另行授权，本次结果不作验收依据。
""", encoding="utf-8")

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "dry"
    samples, subs = build_samples()
    if mode == "dry":
        print(J({"mode": "dry", "model": SETTINGS["model"], "base_url": SETTINGS["base_url"], "image_format": SETTINGS["image_format"],
                 "has_api_key": bool(SETTINGS["api_key"]), "sent_max_tokens": False, "temperature": 0, "timeout_s": TIMEOUT_S,
                 "http_budget": HTTP_BUDGET, "samples_selected": len(samples),
                 "images_ok": sum(1 for x in samples if Path(x["image_path"]).exists()), "substitutions": subs,
                 "prompt_chars": len(PROMPT_B1F), "guard_import": guard_facts_response.__module__,
                 "prompt_sha256_16": hashlib.sha256(PROMPT_B1F.encode()).hexdigest()[:16],
                 "selected": [{"id": x["sample_id"], "g": x["group"], "ref": x["ref"], "kb": x["image_kb"]} for x in samples]}))
        return
    WORK.mkdir(parents=True, exist_ok=True)
    try: stored = json.loads(PILOT.read_text(encoding="utf-8")).get("b1f_prompt", "")
    except (OSError, ValueError): stored = ""
    frames, dumps = [], {}
    replay = mode == "replay"   # 0 HTTP：复用 _work 已存真实输出，只重算派生字段与报告
    if replay:
        CACHE = json.loads((WORK / "raw_responses.json").read_text(encoding="utf-8"))
        for x in json.loads((WORK / "http_log.json").read_text(encoding="utf-8")): x["content"] = (CACHE.get(x.get("tag")) or {}).get("raw", ""); HTTP_LOG.append(x)
    for sm in samples:
        rec = dict(next((x for x in HTTP_LOG if x.get("tag") == sm["sample_id"]), {"attempts": 0, "ok": False})) if replay \
            else one_http(sm["sample_id"], Path(sm["image_path"]))
        row, parsed = evaluate(rec, sm)
        dumps[sm["sample_id"]] = {"raw": rec.get("content", ""), "parsed": parsed, "guard": row["guard"]}
        frames.append(row)
        print(f"[{len(frames)}/{len(samples)}] {sm['sample_id']} http={row['http_status']} parse={row.get('parse_ok')} "
              f"fin={row.get('finish_reason')} compl={(row.get('usage') or {}).get('completion_tokens')} tok={(row.get('usage') or {}).get('total_tokens')} "
              f"ms={row.get('elapsed_ms')} cand={row['candidates']} "
              f"human={row['guard'].get('needs_human_review')}", flush=True)
    try:
        head = subprocess.run(["git", "-C", str(PROJECT), "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception: head = "unknown"  # noqa: BLE001
    rep = {"task": "task-52 real non-blind dev B1f FPR/parse shadow", "generated_at": datetime.now(timezone.utc).isoformat(),
           "branch_head": {"branch": "1218noon", "head": head}, "backend_masked": public_llm_settings(SETTINGS), "temperature": 0,
           "timeout_s": TIMEOUT_S, "sent_max_tokens": False, "prompt_chars": len(PROMPT_B1F), "prompt": PROMPT_B1F,
           "prompt_sha256_16": hashlib.sha256(PROMPT_B1F.encode()).hexdigest()[:16],
           "prompt_identical_to_task48": (stored == PROMPT_B1F) if stored else None,
           "prompt_source": "scripts/prompt_ab_compact_bb_evidence_f_pilot.py:PROMPT_B1F（导入复用，未改写）",
           "guard_version": "src/facts_v2_guard.guard_facts_response (facts-v2-guard-v1, 只读回放)", "samples": frames,
           "summary": agg(frames), "substitutions": subs, "vs_synthetic_pilot_B1f": pilot_compare(),
           "http": {"budget": HTTP_BUDGET, "logical_calls": len(samples), "http_attempts": len(HTTP_LOG), "by_status":
                    {str(x): sum(1 for r in HTTP_LOG if r["status"] == x) for x in {r["status"] for r in HTTP_LOG}},
                    "response_format_downgrades": sum(1 for r in HTTP_LOG if r.get("downgraded_response_format"))},
           "scope_caveat": ("8 张真实 dev 图（4 正例 + 4 正常对照），非盲、样本小；参考来自 dev 报告 confirmed 结论与 labels csv（备注『图内可验证；"
                            "来源标签待用户确认』），非金标。结果是方向性 shadow：不是 FPR 验收、不是准确率、不据此改主线；未跑 blind_v1、未改 src/config、未提交 git。"),
           "key_hygiene": "API Key 只从环境/config 读取，未打印、未写入任何产物；base64 图片不落盘。"}
    if not replay:  # 原始真实输出只在首跑落盘；replay 复用缓存，绝不覆盖成占位数据
        (WORK / "raw_responses.json").write_text(json.dumps(dumps, ensure_ascii=False, indent=2), encoding="utf-8"); (WORK / "http_log.json").write_text(
            json.dumps([{k: val for k, val in r.items() if k != "content"} for r in HTTP_LOG], ensure_ascii=False, indent=2), encoding="utf-8")
    OUT_JSON.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    write_md(rep)
    h = rep["summary"]
    print(J({"http": rep["http"], "headline": {k: h[k] for k in ("http200", "parse_ok", "strict_json", "truncated", "completion_max", "cls_ok", "elapsed_ms_median")},
             "normal_controls": h["normal_controls"], "guard": {k: h["guard"][k] for k in ("accepted_clean", "needs_human", "evidence_property_mismatch",
                             "candidate_weak_evidence", "missing_class_check")}, "md_lines": len(OUT_MD.read_text(encoding="utf-8").splitlines())}))

if __name__ == "__main__":
    main()
