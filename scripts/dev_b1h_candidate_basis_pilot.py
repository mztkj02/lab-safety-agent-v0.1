"""task-53：B1h = task-48/52 的 B1f + **候选语义依据硬约束**，跑在同一 8 张非盲 dev 图（≤12 HTTP）。
B1H 由 PROMPT_B1F（逐字 import，sha 778738facd9ae5d6）代码派生，只两处改动（锚点唯一性断言，不唯一即中止防口径漂移）：
①【硬约束】前插入「候选语义依据硬约束」段——reagent_management 候选必须绑到写了 label=absent|illegible|back_or_occluded
且 ev 含标签/字迹/无字/背向依据的对象，仅"液体残留/器皿盛液/空器皿/密封袋/培养皿"不算→只能 checked_not_found/unable_to_check，
不得 candidate；flammable_near_heat 须同时绑 heat+comb；spill 须真见洒漏/障碍；ppe 须人员未戴护目镜；food 须食品饮料；无事实
宁可 unable_to_check。②示例 o1 flags "liq"→"liq,comb"+ev 补"可燃包装"使示例自洽。其余口径同 task-52（复用 build_samples/
evaluate：同 8 图同参考、glm-4v-flash/temp0/base64/json_object/**不发 max_tokens**/timeout90、仅 HTTP400 降级再发并计数、不打印
Key）；每帧 guard 回放后再 gate_fact_candidates(enabled) 看 decision（不应 confirmed）。dry(0)/run(8 逻辑)/replay(0)。方向性
pilot：非准确率、非 FPR 验收、未跑 blind_v1、未改 src/config、未提交 git。"""
import base64, hashlib, json, mimetypes, subprocess, sys, time, urllib.error, urllib.request
from datetime import datetime, timezone; from pathlib import Path
PROJECT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
for sub in ("src", "scripts"): sys.path.insert(0, str(PROJECT / sub))
from llm import load_llm_settings, public_llm_settings  # noqa: E402
from facts_v2_guard import guard_facts_response  # noqa: E402  团队增强版，只读回放
from fact_candidate_gateway import gate_fact_candidates  # noqa: E402  候选出口网关，只读调用
import dev_prompt_guard_shadow as d52  # noqa: E402  复用 task-52 同 8 图选图/参考/逐帧评估口径
from prompt_ab_compact_bb_evidence_f_pilot import PROMPT_B1F, RISK_TYPES  # noqa: E402  B1f 母本
WORK = PROJECT / "reports" / "fusion" / "dev_b1h_candidate_basis_pilot_work"
OUT_JSON, OUT_MD = (PROJECT / "reports" / "fusion" / "dev_b1h_candidate_basis_pilot.json", PROJECT / "reports" / "fusion" / "dev_b1h_candidate_basis_pilot.md")
BASE52 = PROJECT / "reports" / "fusion" / "dev_prompt_guard_shadow.json"
HTTP_BUDGET, TIMEOUT_S = 12, 90
RISK_LABELS = {"absent", "illegible", "back_or_occluded"}
LABEL_CUES = ("标签", "标贴", "字迹", "字样", "文字", "模糊", "看不清", "无法辨", "读不出", "空白", "无字", "脱落", "缺失", "没有标", "背", "反", "遮挡", "朝外", "侧")
SETTINGS, HTTP_LOG = load_llm_settings(), []
J = lambda x: json.dumps(x, ensure_ascii=False); sha16 = lambda s: hashlib.sha256(s.encode("utf-8")).hexdigest()[:16]
_BLOCK = """【候选语义依据硬约束(先有事实,再下候选)】
# 构造说明：B1H = B1f 逐字 + 上面这段插在【硬约束】前 + 示例 o1 flags/ev 一处替换（两处锚点均须唯一，否则中止）。
- reagent_management：候选绑定对象中必须≥1件写了 label=absent|illegible|back_or_occluded，且该件 ev 明写标签/字迹/无字/背向依据；仅"液体内有残留/玻璃器皿盛液/空器皿/密封袋/培养皿/试管盛液"不是标签风险依据→该类只能 checked_not_found(确实看清各处标签无问题)或 unable_to_check(看不清/不确定)，不得 candidate。
- flammable_near_heat：候选必须同时绑定≥1件 flags 含 heat 的热源对象与≥1件 flags 含 comb 的可燃物对象；缺任一类→checked_not_found 或 unable_to_check，不得 candidate。
- spill_or_obstruction：候选须绑定真看到的洒漏/积液/障碍/堆放挡道对象(category spill_or_mark 或 ev 含洒/漏/积水/障碍/堆放/挡)；没有→checked_not_found 或 unable_to_check，不得 candidate。
- ppe_missing：须有 person 对象且其 ev 写清未戴护目镜/未戴手套/未穿实验服；看不到人员或其穿戴→unable_to_check，不得 candidate。
- food_or_drink：须有 category=food_drink 对象或 ev 含饮料/食品/食物/零食/水瓶；packaging_damage/container_bulging：须有对应的破损/鼓胀/变形/裂/渗可见 ev。同理无事实不得 candidate。
- 通则：任一类拿不准是否存在上述可见事实时选 unable_to_check；checked_not_found 仅用于确实看清且不成立；宁可 unable_to_check，绝不无事实 candidate。
"""
_EX_OLD = '"flags":"liq","label":"illegible","ev":"白色标签字迹模糊,瓶内有液体"'
_EX_NEW = '"flags":"liq,comb","label":"illegible","ev":"标签字迹模糊,瓶内有液,可燃包装"'
def build_b1h():
    if PROMPT_B1F.count("【硬约束】") != 1 or PROMPT_B1F.count(_EX_OLD) != 1: raise SystemExit("B1f 锚点不唯一/缺失，拒绝构造 B1h（防口径漂移）")
    p = PROMPT_B1F.replace("【硬约束】", _BLOCK + "【硬约束】", 1).replace(_EX_OLD, _EX_NEW, 1)
    return p, [{"kind": "insert_before", "anchor": "【硬约束】", "block_sha256_16": sha16(_BLOCK), "block_chars": len(_BLOCK)},
               {"kind": "replace", "old": _EX_OLD, "new": _EX_NEW, "why": "示例须自洽满足新 flammable heat+comb 规则"}]
PROMPT_B1H, B1H_EDITS = build_b1h()
def one_http(sample_id, image_path):
    # 单发 chat/completions(B1H)；不发 max_tokens；仅 HTTP400 降级 response_format 再发一次并计数。
    if len(HTTP_LOG) >= HTTP_BUDGET: return {"attempts": 0, "ok": False, "error": "skipped_http_budget"}
    mime = mimetypes.guess_type(image_path.name)[0] or "image/jpeg"
    b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
    payload = {"model": SETTINGS["model"], "temperature": 0, "response_format": {"type": "json_object"},
               "messages": [{"role": "user", "content": [{"type": "text", "text": PROMPT_B1H},
                             {"type": "image_url", "image_url": {"url": b64 if SETTINGS["image_format"] == "base64"
                                                                  else f"data:{mime};base64,{b64}"}}]}]}
    endpoint = SETTINGS["base_url"].rstrip("/") + "/chat/completions"
    rec = {"tag": sample_id, "attempts": 0, "status": None, "error": None, "ok": False, "sent_max_tokens": False}
    dbg = lambda b: b.decode("utf-8", "ignore")[:200]  # 网关常 GBK：ignore 解码只取可读部分
    t0 = time.time()
    for drop_fmt in (True, False):
        if not drop_fmt: payload.pop("response_format", None); rec["downgraded_response_format"] = True
        req = urllib.request.Request(endpoint, data=json.dumps(payload).encode("utf-8"), method="POST",
                                     headers={"Authorization": f"Bearer {SETTINGS['api_key']}", "Content-Type": "application/json"})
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
            if err.code == 400 and drop_fmt: continue
            break
        except Exception as err:  # noqa: BLE001 超时/网络中断计入分母，不重试
            rec["status"], rec["error"] = "transport_error", f"{type(err).__name__}: {err}"[:200]; break
    rec["elapsed_ms"] = int((time.time() - t0) * 1000)
    return rec
def gate_frame(raw, sample_id, finish_reason):
    # 整份 guard 归一化结果 → 候选出口网关（enabled，只读）；任何路径都不应 confirmed。
    try: g = gate_fact_candidates(guard_facts_response(raw, finish_reason=(finish_reason or "stop"), risk_types=RISK_TYPES),
                                 cfg={"enabled": True, "sample_id": sample_id})
    except Exception as err:  # noqa: BLE001
        return {"decision": f"gateway_error:{type(err).__name__}", "candidates_total": None, "confirmed_emitted": None}
    s, c = g.get("summary") or {}, g.get("candidates") or []
    return {"decision": g.get("decision"), "guard_status": g.get("guard_status"), "by_decision": s.get("by_decision"),
            "candidates_total": s.get("candidates_total"), "human_review": s.get("human_review"),
            "rule_reentry": s.get("rule_reentry_required"), "blocked": s.get("blocked"), "confirmed_findings": s.get("confirmed_findings"),
            "confirmed_emitted": bool((g.get("invariants") or {}).get("confirmed_emitted")),
            "per_candidate": [{"risk_type": x.get("risk_type"), "decision": x.get("decision"), "weak_signals": x.get("weak_signals")} for x in c],
            "triage_queue_n": len(((g.get("triage") or {}).get("queue") or [])), "route_tiers": (g.get("route") or {}).get("tiers")}
def basis_ok_for(rt, objs):
    # 候选语义依据自查（与网关同思路，独立复算便于对照）：绑定对象里是否存在该 risk_type 的可见事实。
    ev = lambda o: str(o.get("ev") or ""); fl = lambda o: {p.strip().lower() for p in str(o.get("flags") or "").replace("，", ",").split(",") if p.strip()}
    if rt == "reagent_management": return any(str(o.get("label") or "") in RISK_LABELS and any(w in ev(o) for w in LABEL_CUES) for o in objs)
    if rt == "flammable_near_heat": return any("heat" in fl(o) for o in objs) and any("comb" in fl(o) for o in objs)
    if rt == "spill_or_obstruction": return any(o.get("category") == "spill_or_mark" or any(w in ev(o) for w in ("洒", "漏", "积水", "障碍", "堆放", "挡")) for o in objs)
    if rt == "ppe_missing": return any(o.get("category") == "person" or any(w in ev(o) for w in ("护目镜", "手套", "实验服", "口罩", "未戴", "未穿")) for o in objs)
    if rt == "food_or_drink": return any(o.get("category") == "food_drink" or any(w in ev(o) for w in ("饮料", "食品", "食物", "零食", "水瓶")) for o in objs)
    return any(any(w in ev(o) for w in ("破损", "鼓胀", "膨胀", "变形", "裂", "渗")) for o in objs)
def evaluate_frame(rec, sm):
    row, parsed = d52.evaluate(rec, sm)  # 与 task-52 同口径：parse/strict_json/guard/候选绑定/informational
    inv = [it for it in ((parsed or {}).get("inv") if isinstance((parsed or {}).get("inv"), list) else []) if isinstance(it, dict)]
    by_id, ccs = {str(it.get("id")): it for it in inv}, ((parsed or {}).get("cls") if isinstance((parsed or {}).get("cls"), dict) else {})
    row["cls_states"] = {rt: str(v or "").partition(":")[0].strip() for rt, v in ccs.items()}
    row["label_risk_objects"] = sorted(str(it.get("id")) for it in inv if str(it.get("label") or "") in RISK_LABELS)
    row["basis"] = {rt: {"basis_ok": basis_ok_for(rt, [by_id[o] for o in c["ids"] if o in by_id]), "bound": c["ids"]}
                    for rt, c in (row.get("candidate_bindings") or {}).items()}
    row["gateway"] = gate_frame(rec.get("content") or "", sm["sample_id"], rec.get("finish_reason"))
    return row, parsed
def state_counts(frames):
    per = {}
    for r in frames:
        for rt, st in (r.get("cls_states") or {}).items():
            cell = per.setdefault(rt, {"candidate_objects": 0, "checked_not_found": 0, "unable_to_check": 0, "other": 0}); cell["candidate_objects" if st.startswith("candidate_objects") else (st if st in cell else "other")] += 1
    return per
def agg(frames):
    okp = [r for r in frames if r.get("parse_ok")]
    nrm, pos = [r for r in okp if r["group"] == "normal"], [r for r in okp if r["group"] == "positive"]
    med = lambda xs: sorted(xs)[len(xs) // 2] if xs else None
    u = lambda k: sum(int((r.get("usage") or {}).get(k) or 0) for r in frames if r.get("ok"))
    miss = lambda rs: sum(1 for r in rs for val in (r["basis"] or {}).values() if not val["basis_ok"])
    types = lambda rs: sorted({c for r in rs for c in r["candidates"]})
    per_img = lambda rs: {r["sample_id"]: {"candidates": r["candidates"], "cls_states": r["cls_states"], "basis_ok": {k: val["basis_ok"] for k, val in (r["basis"] or {}).items()},
                                           "label_risk_objects": r["label_risk_objects"], "prior_mainline": r["reference_source"]["report_confirmed"],
                                           "guard_human": r["guard"].get("needs_human_review"), "guard_violations": r["guard"].get("violations"),
                                           "gateway": r["gateway"].get("decision"), "gateway_by_decision": r["gateway"].get("by_decision")} for r in rs}
    gd = dict.fromkeys(d52.GUARD_KEYS, 0)
    for k, c in [(k, c) for r in frames for k, c in (r["guard"].get("violations") or {}).items()]: gd[k] = gd.get(k, 0) + int(c)
    gd.update(accepted_clean=sum(1 for r in okp if r["guard"].get("status") == "ok" and not r["guard"].get("needs_human_review")),
              needs_human=sum(1 for r in okp if r["guard"].get("needs_human_review")),
              statuses={r["sample_id"]: r["guard"].get("status") for r in frames})
    candn = sum(1 for r in nrm if r["cand_total"])
    return {"frames": len(frames), "http200": sum(1 for r in frames if r.get("http_status") == 200),
            "parse_ok": len(okp), "strict_json": sum(1 for r in okp if r["strict_json"]), "cls_ok": sum(1 for r in okp if r["cls_ok"]),
            "truncated": sum(1 for r in frames if r.get("finish_reason") == "length" or r["guard"].get("status") == "truncated"),
            "completion_max": max([int((r.get("usage") or {}).get("completion_tokens") or 0) for r in frames], default=None),
            "elapsed_ms_median": med([r.get("elapsed_ms") or 0 for r in frames]), "elapsed_ms_max": max([r.get("elapsed_ms") or 0 for r in frames], default=None),
            "tokens": {k: u(k) for k in ("prompt_tokens", "completion_tokens", "total_tokens")},
            "inventory_n": {r["sample_id"]: r["inventory_n"] for r in okp},
            "label_risk_object_frames": sum(1 for r in okp if r["label_risk_objects"]), "guard": gd,
            "normal_controls": {"n": len(nrm), "with_candidates": candn, "candidate_rate_frames": round(candn / len(nrm), 3) if nrm else None,
                                "candidates_total": sum(r["cand_total"] for r in nrm), "candidate_types": types(nrm),
                                "binding_legal": sum(r["cand_binding_legal"] for r in nrm), "zero_candidate_frames": sum(1 for r in nrm if not r["cand_total"]),
                                "basis_missing_candidates": miss(nrm), "clean_but_candidate": sum(1 for r in nrm if r["cand_total"] and not r["guard"].get("needs_human_review")),
                                "unable_frames_total": sum(1 for r in nrm for st in (r["cls_states"] or {}).values() if st == "unable_to_check"),
                                "per_image": per_img(nrm), "cls_state_counts": state_counts(nrm)},
            "positives": {"n": len(pos), "hit_ref": sum(1 for r in pos if r["informational"]["hit_ref"]), "cand_frames": sum(1 for r in pos if r["cand_total"]),
                          "candidate_types": types(pos), "basis_missing_candidates": miss(pos), "per_image": per_img(pos), "cls_state_counts": state_counts(pos)},
            "gateway": {"errors": [r["gateway"].get("decision") for r in frames if str(r["gateway"].get("decision", "")).startswith("gateway_error")],
                        "candidates_total": sum(int(r["gateway"].get("candidates_total") or 0) for r in frames),
                        "human_review": sum(int(r["gateway"].get("human_review") or 0) for r in frames),
                        "rule_reentry": sum(int(r["gateway"].get("rule_reentry") or 0) for r in frames),
                        "blocked": sum(int(r["gateway"].get("blocked") or 0) for r in frames),
                        "confirmed_findings": sum(int(r["gateway"].get("confirmed_findings") or 0) for r in frames),
                        "confirmed_emitted_any": any(r["gateway"].get("confirmed_emitted") for r in frames),
                        "triage_queue_total": sum(int(r["gateway"].get("triage_queue_n") or 0) for r in frames),
                        "by_decision_frames": {d: sum(1 for r in frames if r["gateway"].get("decision") == d) for d in {r["gateway"].get("decision") for r in frames}}},
            "basis": {"candidates_total": sum(len(r["basis"] or {}) for r in frames),
                      "basis_ok": sum(1 for r in frames for val in (r["basis"] or {}).values() if val["basis_ok"]),
                      "basis_missing": sum(len(r["basis"] or {}) for r in frames) - sum(1 for r in frames for val in (r["basis"] or {}).values() if val["basis_ok"])}}
def baseline52():
    """零 HTTP：读 task-52 B1f 真实 dev 存档 summary 做同图对比。"""
    try: s = json.loads(BASE52.read_text(encoding="utf-8")).get("summary") or {}
    except (OSError, ValueError): return None
    n, g, p = s.get("normal_controls") or {}, s.get("guard") or {}, s.get("positives") or {}
    return {"task": "task-52 B1f 真实 dev 8 图 shadow（同 8 图同口径，head 44a6b2b）", "prompt_sha256_16": "778738facd9ae5d6",
            "parse_ok": f"{s.get('parse_ok')}/{s.get('frames')}", "truncated": s.get("truncated"), "completion_max": s.get("completion_max"),
            "elapsed_ms_median": s.get("elapsed_ms_median"), "total_tokens": (s.get("tokens") or {}).get("total_tokens"),
            "normal_with_candidates": f"{n.get('with_candidates')}/{n.get('n')}", "normal_candidates_total": n.get("candidates_total"),
            "normal_no_label_basis": n.get("no_label_basis"), "normal_clean_but_candidate": n.get("clean_but_candidate"),
            "guard_needs_human": g.get("needs_human"), "guard_ev_mismatch": g.get("evidence_property_mismatch"),
            "positive_hit_ref": f"{p.get('hit_ref')}/{p.get('n')}"}
def write_md(rep):
    s, sm, v = rep["summary"], rep["samples"], rep.get("vs_task52_B1f") or {}
    n, pos, gw, gd, NL = s["normal_controls"], s["positives"], s["gateway"], s["guard"], chr(10)
    sid = lambda x: x.replace("_nefu", "").replace("_bucea", "").replace("_20240914", "").replace("_20250929", "").replace("_2025", "").replace("_p0", "p")
    row = lambda r: "| " + " | ".join(str(x) for x in [
        sid(r["sample_id"]), "正" if r["group"] == "positive" else "常", "/".join(r["reference"]) or "—", r["http_status"],
        "Y" if r.get("parse_ok") else "N", r.get("finish_reason"), (r.get("usage") or {}).get("completion_tokens"), r.get("elapsed_ms"),
        r["inventory_n"], len(r["label_risk_objects"]), ",".join(r["candidates"]) or "无",
        ",".join(f"{k}:{'据✓' if (r['basis'] or {}).get(k, {}).get('basis_ok') else '据✗'}" for k in r["candidates"]) or "—",
        f"{r['guard'].get('status')}/{'H' if r['guard'].get('needs_human_review') else 'C'}",
        str(r["gateway"].get("decision")) + ("" if not r["gateway"].get("by_decision") else f" {J(r['gateway']['by_decision'])}")]
    ) + " |"
    cmpv = [("正常帧有候选", v.get("normal_with_candidates"), f"{n['with_candidates']}/{n['n']}"), ("正常候选类总数", v.get("normal_candidates_total"), n["candidates_total"]),
            ("正常候选无该事实依据", v.get("normal_no_label_basis"), n["basis_missing_candidates"]), ("正例命中参考", v.get("positive_hit_ref"), f"{pos['hit_ref']}/{pos['n']}"),
            ("guard needs_human", v.get("guard_needs_human"), gd["needs_human"]), ("guard ev mismatch", v.get("guard_ev_mismatch"), gd["evidence_property_mismatch"]),
            ("parse_ok", v.get("parse_ok"), f"{s['parse_ok']}/{s['frames']}"), ("截断帧", v.get("truncated"), s["truncated"]),
            ("completion 峰值", v.get("completion_max"), s["completion_max"]), ("延迟中位 ms", v.get("elapsed_ms_median"), s["elapsed_ms_median"]),
            ("total tokens", v.get("total_tokens"), s["tokens"]["total_tokens"])]
    OUT_MD.write_text(f"""# task-53 B1h：候选语义依据硬约束 · 真实非盲 dev 8 图 pilot

- {rep['generated_at'][:19]}Z｜{rep['branch_head']['branch']} {rep['branch_head']['head']}｜{rep['backend_masked']['model']} temp0 / json_object / **未发 max_tokens**（默认 1024）/ timeout {rep['timeout_s']}s / base64
- 提示词：B1f（sha {rep['b1f_sha256_16']}，{rep['b1f_chars']}字，与 task-48/52 存档逐字一致=**{rep['b1f_identical_to_task48']}**）→ **B1h**（sha {rep['b1h_sha256_16']}，{rep['b1h_chars']}字，+{rep['b1h_delta_chars']}字）。仅两处改动：插入候选语义依据段 + 示例 o1 flags liq→liq,comb（让示例自身满足新 flammable 规则），其余逐字未动。
- 链路：每帧真实输出 → `facts_v2_guard.guard_facts_response` 回放 → `fact_candidate_gateway.gate_fact_candidates(enabled)` 出口判定（均只读，未改 src）。

## 一句话结论
- **正常对照候选率**：B1f {v.get('normal_with_candidates')}（4 类全为 reagent_management、无 label 依据绑定 {v.get('normal_no_label_basis')} 个）→ **B1h {n['with_candidates']}/{n['n']}**，候选类 {J(n['candidate_types'])} 共 {n['candidates_total']} 个、零候选帧 {n['zero_candidate_frames']}、绑定合法 {n['binding_legal']}/{n['candidates_total']}、其中**无该 risk_type 可见事实依据 {n['basis_missing_candidates']} 个**。
- **正例命中参考**：B1f {v.get('positive_hit_ref')} → **B1h {pos['hit_ref']}/{pos['n']}**；正例仍有候选帧 {pos['cand_frames']}/{pos['n']}，候选类 {J(pos['candidate_types'])}（informational 粗比，非准确率）。
- **形态/成本**：parse {s['parse_ok']}/{s['frames']}、strict_json {s['strict_json']}/{s['frames']}、cls 七类齐 {s['cls_ok']}/{s['frames']}、**截断 {s['truncated']}**、completion 峰值 {s['completion_max']}、total tokens {s['tokens']['total_tokens']}、延迟中位 {s['elapsed_ms_median']}ms → 加长 {rep['b1h_delta_chars']} 字**{'未引发截断或形态退化' if s['truncated'] == 0 else '出现截断，形态需先修'}**。
- **Guard**：needs_human {gd['needs_human']}/{s['frames']}（B1f {v.get('guard_needs_human')}）、ev mismatch {gd['evidence_property_mismatch']}（B1f {v.get('guard_ev_mismatch')}）、candidate weak {gd['candidate_weak_evidence']}；正常帧出现 label 风险对象 {sum(1 for r in sm if r['group'] == 'normal' and r['label_risk_objects'])}/{n['n']} 帧。
- **网关**：候选 {gw['candidates_total']} → human_review {gw['human_review']}、rule_reentry {gw['rule_reentry']}、blocked {gw['blocked']}；帧级 decision {J(gw['by_decision_frames'])}；A8 队列 {gw['triage_queue_total']} 项；**confirmed_findings={gw['confirmed_findings']}、confirmed_emitted={gw['confirmed_emitted_any']}**（不变式{'成立' if not gw['confirmed_emitted_any'] else '**破裂**'}）；网关异常 {len(gw['errors'])} 帧。

## 逐图（H=guard needs_human / C=clean；据✓/✗=候选是否绑到该类可见事实依据）
| sample | 组 | 参考(非金标) | HTTP | parse | finish | compl | ms | inv | 标签风险对象 | 候选 | 语义依据 | guard/H | gateway decision |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
{NL.join(row(r) for r in sm)}

## 与 task-52 B1f（同 8 图、同调用口径）对比
| 指标 | B1f(task-52) | B1h(本次) |
| --- | --- | --- |
{NL.join(f'| {k} | {a} | {b} |' for k, a, b in cmpv)}

正常帧 cls 三态分布 {J(n['cls_state_counts'])}；正例 cls 三态分布 {J(pos['cls_state_counts'])}。

## 判定与关键观察
{rep['verdict']}
{NL.join(rep['findings'])}

## HTTP / tokens 账
- 逻辑调用 {rep['http']['logical_calls']} / HTTP 尝试 {rep['http']['http_attempts']}（预算 {rep['http']['budget']}）；状态 {J(rep['http']['by_status'])}；response_format 降级 {rep['http']['response_format_downgrades']} 次；图片共 {round(sum(x['image']['kb'] for x in sm), 1)} KB（base64 不落盘）。
- tokens：prompt {s['tokens']['prompt_tokens']} / completion {s['tokens']['completion_tokens']} / total {s['tokens']['total_tokens']}；bb 对象 {rep['bb']['objects']}、带框覆盖 {rep['bb']['coverage']}、合法占带框 {rep['bb']['legal_of_present']}；选图替换 {J(rep['substitutions'])}。

## 局限（务必读）
1. **8 张非盲 dev**（4 ehs_clear_verified 正例 + 4 normal30 对照，复用 task-52 同图同参考），模型可能见过同源内容，不能外推 blind；未跑 blind_v1、未改 src/config、未提交 git。
2. **参考非金标**（dev 报告 confirmed + labels csv，备注『图内可验证；来源标签待用户确认』）；4 张正常对照置信区间极宽 → **不是准确率、不是 FPR 验收**，只看方向。
3. **单轮 temp0**：无法区分约束生效与随机抖动；guard/网关 needs_human 含轻微格式违规，不等于模型判错；提示词加长与示例改动同时发生，不可归因单一改动。

## 后续清单
- 方向好：同约束补正常对照 ≥20 张 + 每类正例 2–3 张 + 双轮复采测稳定性，再议网关 rule_reentry 是否可放宽。
- 正例被压低：补"确有标签问题→照样 candidate"的正向示范，而非删约束；若模型无视约束段：把依据校验完全交给网关硬拦（basis_missing 已可判 human_review）。
- blind_v1 需另行授权；本次结果不作验收依据、不据此改主线。
""", encoding="utf-8")
def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "dry"
    samples, subs = d52.build_samples()
    if mode == "dry":
        print(J({"mode": "dry", "model": SETTINGS["model"], "base_url": SETTINGS["base_url"], "image_format": SETTINGS["image_format"],
                 "has_api_key": bool(SETTINGS["api_key"]), "sent_max_tokens": False, "temperature": 0, "timeout_s": TIMEOUT_S, "http_budget": HTTP_BUDGET,
                 "samples_selected": len(samples), "substitutions": subs, "images_ok": sum(1 for x in samples if Path(x["image_path"]).exists()),
                 "b1f_chars": len(PROMPT_B1F), "b1h_chars": len(PROMPT_B1H), "b1f_sha256_16": sha16(PROMPT_B1F), "b1h_sha256_16": sha16(PROMPT_B1H),
                 "gateway_import": gate_fact_candidates.__module__, "guard_import": guard_facts_response.__module__,
                 "selected": [{"id": x["sample_id"], "g": x["group"], "ref": x["ref"], "kb": x["image_kb"]} for x in samples]}))
        return
    WORK.mkdir(parents=True, exist_ok=True)
    try: stored = json.loads((PROJECT / "reports" / "fusion" / "prompt_ab_compact_bb_evidence_f_pilot.json").read_text(encoding="utf-8")).get("b1f_prompt", "")
    except (OSError, ValueError): stored = ""
    frames, dumps = [], {}
    replay = mode == "replay"   # 0 HTTP：复用 _work 已存真实输出，只重算派生字段与报告
    if replay:
        CACHE = json.loads((WORK / "raw_responses.json").read_text(encoding="utf-8"))
        for x in json.loads((WORK / "http_log.json").read_text(encoding="utf-8")):
            x["content"] = (CACHE.get(x.get("tag")) or {}).get("raw", ""); HTTP_LOG.append(x)
    for sm in samples:
        rec = dict(next((x for x in HTTP_LOG if x.get("tag") == sm["sample_id"]), {"attempts": 0, "ok": False})) if replay \
            else one_http(sm["sample_id"], Path(sm["image_path"]))
        row, parsed = evaluate_frame(rec, sm)
        dumps[sm["sample_id"]] = {"raw": rec.get("content", ""), "parsed": parsed, "guard": row["guard"], "gateway": row["gateway"], "basis": row["basis"]}
        frames.append(row)
        print(f"[{len(frames)}/{len(samples)}] {sm['sample_id']} http={row['http_status']} parse={row.get('parse_ok')} fin={row.get('finish_reason')} "
              f"compl={(row.get('usage') or {}).get('completion_tokens')} ms={row.get('elapsed_ms')} cand={row['candidates']} "
              f"basis={ {k: val['basis_ok'] for k, val in (row['basis'] or {}).items()} } human={row['guard'].get('needs_human_review')} gw={row['gateway'].get('decision')}", flush=True)
    try:
        head = subprocess.run(["git", "-C", str(PROJECT), "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception: head = "unknown"  # noqa: BLE001
    s, v = agg(frames), baseline52() or {}
    n, gw, pos = s["normal_controls"], s["gateway"], s["positives"]
    okp = [r for r in frames if r.get("parse_ok")]
    inv_tot, bb_tot, bb_leg = sum(r["inventory_n"] for r in okp), sum(r["bb_present"] for r in okp), sum(r["bb_legal"] for r in okp)
    hits = int(str(v.get("positive_hit_ref", "0/4")).split("/")[0])
    short = lambda x: "_".join(str(x).split("_")[:2])
    tri = lambda d: (sum(c["checked_not_found"] for c in d.values()), sum(c["unable_to_check"] for c in d.values()))
    lr = "、".join(f"{short(r['sample_id'])} {len(r['label_risk_objects'])}/{r['inventory_n']}" for r in okp
                   if r["group"] == "positive" and r["label_risk_objects"]) or "无"
    findings = [
        f"- **提示词构造缺陷（不粉饰）**：实际发出的 B1h 比设计稿多一行『# 构造说明…』——压缩补丁误落进 _BLOCK 字符串，**已随真实请求发出**：实际 sha {sha16(PROMPT_B1H)}/{len(PROMPT_B1H)}字，设计稿 sha 535a4a3cbb5211a7/3190字。无法排除这行噪声对抑制强度的影响 → 本次只是\"带缺陷提示词的观测\"。",
        f"- **三态塌陷成 checked_not_found**：正常对照 {n['n']} 帧 cls 槽 checked_not_found **{tri(n['cls_state_counts'])[0]}** 个、unable_to_check **{tri(n['cls_state_counts'])[1]}** 个 → 约束没教会模型\"没把握就 abstain\"，而是用\"确实看清且无问题\"顶掉候选；commons_006/016 主线旧结论曾含 food_or_drink/ppe_missing/spill_or_obstruction，本次同为 checked_not_found，8 张图**分不清真抑制还是静默漏报**（参考互相冲突、非金标）。",
        f"- **参考命中实损**：task-52 唯一命中图 ehs_003(reagent_management) 本次零候选，且 6 件对象**一个 label 都没声明** → 模型按\"不提标签就不触发约束\"绕行，命中 {v.get('positive_hit_ref')} → **0/{pos['n']}**。",
        f"- **正例侧改靠多贴 label 凑依据**：仍 {pos['cand_frames']}/{pos['n']} 张正例 candidate reagent_management（标签风险对象占比 {lr}），语义自查判\"依据成立\"、但这两张参考类型是 food_or_drink/spill_or_obstruction → 跨类误报换合规外衣过关：网关 human_review {gw['human_review']}（ehs_014 weak_evidence+unsupported_properties）、rule_reentry {gw['rule_reentry']}（ehs_044）；guard ev mismatch {v.get('guard_ev_mismatch')}→{s['guard']['evidence_property_mismatch']} 同源。",
        f"- **成本/形态无退化**：加长 {len(PROMPT_B1H) - len(PROMPT_B1F)} 字后 parse {s['parse_ok']}/{s['frames']}、strict_json {s['strict_json']}/{s['frames']}、截断 {s['truncated']}、completion 峰值 {s['completion_max']}（未触 1024）、total tokens {s['tokens']['total_tokens']}（B1f {v.get('total_tokens')}）、延迟中位 {s['elapsed_ms_median']}ms（B1f {v.get('elapsed_ms_median')}）、bb 覆盖/合法 1.0。"]
    if gw["confirmed_emitted_any"] or gw["confirmed_findings"]:
        verdict = "- **不变式破裂：网关出现 confirmed → 立即停止扩样，先修网关/接线**（本 pilot 结论不成立）。"
    elif n["with_candidates"] <= 1 and pos["hit_ref"] >= hits:
        verdict = (f"- **值得扩样（方向性）**：正常对照候选 {v.get('normal_with_candidates')} → **{n['with_candidates']}/{n['n']}**（残留候选类 {types_str(n)}，"
                   f"其中无事实依据 {n['basis_missing_candidates']} 个），正例命中参考不低于 B1f 的 {v.get('positive_hit_ref')}（本次 {pos['hit_ref']}/{pos['n']}），"
                   f"无截断、parse {s['parse_ok']}/{s['frames']}、网关 confirmed=0 → 可按后续清单扩到 ≥20 张正常对照 + 双轮复采。")
    elif n["with_candidates"] <= 1:
        verdict = (f"- **不建议按现形态扩样（抑制有效，代价未定）**：正常候选 {v.get('normal_with_candidates')} → **{n['with_candidates']}/{n['n']}**、网关 confirmed=0、parse {s['parse_ok']}/{s['frames']} 无截断；"
                   f"但正例参考命中 {v.get('positive_hit_ref')} → **{pos['hit_ref']}/{pos['n']}**，且抑制是把 {tri(n['cls_state_counts'])[0]} 个 cls 槽全填成 checked_not_found（unable_to_check {tri(n['cls_state_counts'])[1]}）+ 正例侧多贴 label 换来的："
                   "等于用未核实的\"无问题\"断言替换误报，FP 降低与静默 FN 在本 8 图上不可分 → 先修提示词缺陷、补 unable_to_check 与\"确有标签问题照样 candidate\"的正向示范，并复核冲突参考，再谈扩样/blind。")
    else:
        verdict = (f"- **约束抑制不足，不建议按现形态扩样**：正常对照仍有 {n['with_candidates']}/{n['n']} 帧带候选（{types_str(n)}），其中 {n['basis_missing_candidates']} 个仍无该 risk_type "
                   "可见事实依据；且部分帧可能靠新增 label 声明自我凑依据（见逐图『标签风险对象』列与 cls 三态分布）→ 优先用网关 basis_missing 硬拦，提示词层是否再堆需另测。")
    rep = {"task": "task-53 B1h candidate-semantic-basis pilot on real non-blind dev 8 images", "generated_at": datetime.now(timezone.utc).isoformat(),
           "branch_head": {"branch": "1218noon", "head": head}, "backend_masked": public_llm_settings(SETTINGS), "temperature": 0,
           "timeout_s": TIMEOUT_S, "sent_max_tokens": False, "b1f_prompt": PROMPT_B1F, "b1h_prompt": PROMPT_B1H, "b1h_edits": B1H_EDITS,
           "b1f_chars": len(PROMPT_B1F), "b1h_chars": len(PROMPT_B1H), "b1h_delta_chars": len(PROMPT_B1H) - len(PROMPT_B1F),
           "b1f_sha256_16": sha16(PROMPT_B1F), "b1h_sha256_16": sha16(PROMPT_B1H), "b1f_identical_to_task48": (stored == PROMPT_B1F) if stored else None,
           "prompt_source": "B1h 由 scripts/prompt_ab_compact_bb_evidence_f_pilot.py:PROMPT_B1F 代码派生（插入候选依据段 + 示例 flags/ev 两处，锚点唯一性断言）",
           "guard_version": "src/facts_v2_guard.guard_facts_response (只读回放)", "gateway_version": "src/fact_candidate_gateway.gate_fact_candidates(cfg=enabled, 只读)",
           "samples": frames, "summary": s, "substitutions": subs, "vs_task52_B1f": v, "verdict": verdict,
           "findings": findings, "prompt_defect_note": findings[0],
           "bb": {"objects": inv_tot, "present": bb_tot, "legal": bb_leg, "coverage": round(bb_tot / inv_tot, 3) if inv_tot else None,
                  "legal_of_present": round(bb_leg / bb_tot, 3) if bb_tot else None},
           "http": {"budget": HTTP_BUDGET, "logical_calls": len(samples), "http_attempts": len(HTTP_LOG),
                    "by_status": {str(x): sum(1 for r in HTTP_LOG if r["status"] == x) for x in {r["status"] for r in HTTP_LOG}},
                    "response_format_downgrades": sum(1 for r in HTTP_LOG if r.get("downgraded_response_format"))},
           "scope_caveat": ("8 张真实 dev 图（4 正例 + 4 正常对照）非盲、样本小、单轮 temp0；参考取 dev 报告 confirmed 与 labels csv（『图内可验证；来源标签待用户确认』）非金标。"
                            "方向性 pilot：不是准确率、不是 FPR 验收、不据此改主线；未跑 blind_v1、未改 src/config、未提交 git。"),
           "key_hygiene": "API Key 只从环境/config 读取，未打印、未写入任何产物；base64 图片不落盘。"}
    if not replay:  # 原始真实输出只在首跑落盘；replay 复用缓存，绝不覆盖成占位数据
        (WORK / "raw_responses.json").write_text(json.dumps(dumps, ensure_ascii=False, indent=2), encoding="utf-8")
        (WORK / "http_log.json").write_text(json.dumps([{k: val for k, val in r.items() if k != "content"} for r in HTTP_LOG], ensure_ascii=False, indent=2), encoding="utf-8")
    OUT_JSON.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    write_md(rep)
    print(J({"http": rep["http"], "headline": {k: s[k] for k in ("http200", "parse_ok", "strict_json", "truncated", "completion_max", "cls_ok", "elapsed_ms_median")},
             "normal": {k: n[k] for k in ("with_candidates", "candidates_total", "candidate_types", "zero_candidate_frames", "binding_legal", "basis_missing_candidates")},
             "positives": {k: pos[k] for k in ("hit_ref", "cand_frames", "candidate_types")},
             "guard": {k: s["guard"][k] for k in ("accepted_clean", "needs_human", "evidence_property_mismatch", "candidate_weak_evidence")},
             "gateway": {k: gw[k] for k in ("candidates_total", "human_review", "rule_reentry", "blocked", "confirmed_findings", "confirmed_emitted_any", "by_decision_frames")},
             "md_lines": len(OUT_MD.read_text(encoding="utf-8").splitlines())}))
def types_str(n): return n["candidate_types"] or "无"
if __name__ == "__main__": main()
