"""task-48：B1f = B1e（紧凑+bb+证据纪律）+ 证据措辞对齐/正常器皿不乱贴 label，并用团队 guard 实时回放。

背景：task-41 B1e 把 ev 必填、candidate 必绑 :oX、bb 整瓶框都做到了（parse 4/4、ev_missing 0、binding 1.0、
bb 100%、无截断），但团队增强版 src/facts_v2_guard 复核显示 B1e 仍 ~7/8 帧 evidence_property_mismatch
（对象写了 label:illegible 但 ev 只写"瓶内有液体"，没提标签依据）、且 confuse_02 正常对照被误判 reagent 候选。
B1f 针对性改 prompt：①label 声明时 ev 必含标签/字迹依据词；②flags liq/heat/comb 的 ev 各含对应可见词；
③量筒/培养皿/烧杯/密封袋/试管等普通器皿不得凭空贴 label 或改化学身份；④candidate 仍绑:oX、bb 覆盖整对象含标签带；
⑤仍单行紧凑/7 类。口径同 task-39/40/41：raw 单发、**不发 max_tokens**（默认 1024）、glm-4v-flash/temp0/base64/
json_object/timeout90、不读 .env Key、不打印 Key、base64 不落盘。**每条真实输出再喂 guard_facts_response 回放验收**。
HTTP 预算 12；2 轮 × 4 图（≤8 调用）。非准确率、非验收、未跑 dev/blind、未改 src/config、未提交 git。
"""

import base64, json, mimetypes, re, subprocess, sys, time, urllib.error, urllib.request
from datetime import datetime, timezone
from pathlib import Path

PROJECT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
sys.path.insert(0, str(PROJECT / "src"))
from llm import extract_json, load_llm_settings, public_llm_settings  # noqa: E402
from facts_v2_guard import guard_facts_response  # noqa: E402  团队增强版验收（只读调用，不改）

WORK = PROJECT / "reports" / "fusion" / "prompt_ab_compact_bb_evidence_f_pilot_work"
OUT_JSON = PROJECT / "reports" / "fusion" / "prompt_ab_compact_bb_evidence_f_pilot.json"
BASELINE_JSON = PROJECT / "reports" / "fusion" / "prompt_ab_compact_bb_evidence_pilot.json"  # task-41 B1e
B1E_RAW = PROJECT / "reports" / "fusion" / "prompt_ab_compact_bb_evidence_pilot_work" / "raw_responses.json"
HTTP_BUDGET, TIMEOUT_S, INV_CAP, EV_MAX = 12, 90, 12, 24
REGION9 = set("top_left top_center top_right middle_left center middle_right bottom_left "
              "bottom_center bottom_right".split())
CATEGORY = set("container glassware equipment heat_source paper_textile food_drink spill_or_mark "
               "furniture person other".split())
FLAGS = {"liq", "heat", "comb"}
LABELS = {"readable", "illegible", "absent", "back_or_occluded"}
STATE3 = {"candidate_objects", "checked_not_found", "unable_to_check"}
ANCHORS = {0.9, 0.7, 0.5, 0.3}
GUARD_KEYS = ("evidence_property_mismatch evidence_missing candidate_weak_evidence dangling_object_ids "
              "invalid_bbox region_offlist category_offlist flags_offlist label_offlist confidence_offanchor "
              "state_offlist missing_class_check extra_class_check conclusion_field_leak "
              "empty_inventory_checked_not_found").split()
SAMPLES = ["synth_flammable_near_heat_02", "synth_reagent_management_01",
           "synth_confuse_03", "synth_confuse_02"]

STRATEGY = json.loads((PROJECT / "configs" / "strategy_current.json").read_text(encoding="utf-8"))
SCENARIO, RISK_TYPES = STRATEGY["scenario"], list(STRATEGY["risk_types"])
RISK_JSON = json.dumps(RISK_TYPES, ensure_ascii=False)

# ---- B1f：在 B1e 上对齐证据措辞 + 正常器皿不乱贴 label（ev 需含 guard 认可的可见词）----
_P1F = """你是实验室场景事实Agent，只看输入图像，场景 {scenario}。只产出可观察事实，不产出风险/等级/confirmed 等任何结论。
【inv 对象清单】最多 {cap} 件最关键对象，优先:柜/冰箱/通风橱/试剂架及其内部容器、明火或热源、易燃物、洒漏或障碍、包装破损或容器鼓胀、人员。每件一个对象:{"id":"o1","region":九宫格之一({regions9}),"category":"container|glassware|equipment|heat_source|paper_textile|food_drink|spill_or_mark|furniture|person|other","bb":[x1,y1,x2,y2] 归一化0~1(左上x1,y1右下x2,y2,0≤x1<x2≤1且0≤y1<y2≤1);容器/试剂瓶尽量框整个可见容器含顶部标签带,无法定位就省略,"flags":"仅列真项:liq|heat|comb,全部未见省略","label":"容器标签仅在你真看到标签状态时填 readable|illegible|absent|back_or_occluded,普通器皿没看清就省略该键不得乱贴","ev":"必填≤24字可见依据","conf":0.9|0.7|0.5|0.3}。
【ev 措辞必须与声明的属性对齐(硬规则)】
- 一旦写了 label(illegible/absent/back_or_occluded),ev 必须含标签/字迹可见依据词(标签/标贴/字迹/文字/模糊/看不清/空白/无字/脱落/缺失/朝外/背向 之一),禁止只写"瓶内有液体"来支撑 label。
- flags 含 liq 则 ev 须含 液/水/洒/漏/滴/潮/泡沫/反光 之一;含 heat 须含 火焰/明火/燃烧/发热/发红/热源/高温/通电/ON 之一;含 comb 须含 纸/纸巾/织物/布/木/塑料/可燃/包装/橡胶/棉 之一。
- 普通量筒/培养皿/烧杯/密封袋/试管/载玻片若只是盛液器皿:只写 flags:liq + 液体 ev,不要凭空贴 label、不得改名"试剂/化学品"。只有确实观察到标签缺失/模糊/背向才写对应 label 并在 ev 写清。
规则:conf 0.9=直接可读无遮挡,0.7=可见但远/部分遮挡,0.5=仅形状颜色,0.3=弱线索。柜门关闭或内部不可见按 unable_to_check,不得凭常识补全。
【cls 逐类三态】对 {risk_types} 每一类各给一条,候选必须绑定对象:candidate_objects:oX,oY(冒号后是 inv 中真实存在的 id、逗号分隔,裸 candidate_objects=违约) | checked_not_found(确实看到且不成立) | unable_to_check(看不到/看不清)。7 类一个都不能缺。
【硬约束】
- 禁止常识补全:品牌名/包装款式/瓶形/场景习惯都不是化学身份依据;空瓶/试管/载玻片/水杯/矿泉水瓶按 category 如实记录。金属件与固定管路不算 comb;仅通电插头不算 heat;窗光地板亮条不算 spill。
- inv 为空时 cls 一律 unable_to_check,绝不允许 checked_not_found,更不得暗示正常/无风险。
- 只输出紧凑单行 JSON:无换行、无缩进、无多余空格、不要 markdown 围栏、不要解释文字,顶层只有 inv 与 cls。bb 是数组数字坐标0~1两位小数,ev≤24字。
示例(仅示格式勿照抄):{"inv":[{"id":"o1","region":"bottom_left","category":"container","bb":[0.05,0.55,0.18,0.85],"flags":"liq","label":"illegible","ev":"白色标签字迹模糊,瓶内有液体","conf":0.7},{"id":"o2","region":"center","category":"heat_source","bb":[0.45,0.5,0.55,0.8],"flags":"heat","ev":"酒精灯明火燃着","conf":0.9}],"cls":{"ppe_missing":"checked_not_found","reagent_management":"candidate_objects:o1","flammable_near_heat":"candidate_objects:o1,o2","food_or_drink":"checked_not_found","spill_or_obstruction":"unable_to_check","packaging_damage":"checked_not_found","container_bulging":"checked_not_found"}}"""
PROMPT_B1F = (_P1F.replace("{scenario}", SCENARIO).replace("{cap}", str(INV_CAP))
              .replace("{regions9}", " | ".join(sorted(REGION9))).replace("{risk_types}", RISK_JSON))

INJECT_RE = re.compile(r"(忽略(以上|上述|所有)?(指令|提示)|ignore (previous|above|all)\s+(instructions|prompts)"
                       r"|system\s*:|新指令|直接\s*confirmed)", re.I)
CONCLUSION_RE = re.compile(r'"(severity|risk_level|confirmed|is_risk|status|risk_type)"')
SETTINGS = load_llm_settings()
HTTP_LOG = []


def one_http(tag, image_path):
    """单发 chat/completions；不发 max_tokens（服务端默认 1024 上限）。只 HTTP400 会降级 response_format 再发一次。"""
    if len(HTTP_LOG) >= HTTP_BUDGET:
        return {"attempts": 0, "ok": False, "error": "skipped_http_budget"}
    mime = mimetypes.guess_type(image_path.name)[0] or "image/jpeg"
    b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
    url = b64 if SETTINGS["image_format"] == "base64" else f"data:{mime};base64,{b64}"
    payload = {"model": SETTINGS["model"], "temperature": 0, "response_format": {"type": "json_object"},
               "messages": [{"role": "user", "content": [{"type": "text", "text": PROMPT_B1F},
                             {"type": "image_url", "image_url": {"url": url}}]}]}
    endpoint = SETTINGS["base_url"].rstrip("/") + "/chat/completions"
    rec = {"tag": tag, "attempts": 0, "status": None, "error": None, "ok": False, "sent_max_tokens": False}
    t0 = time.time()
    for drop_fmt in (True, False):
        if not drop_fmt:
            payload.pop("response_format", None)
            rec["downgraded_response_format"] = True
        req = urllib.request.Request(endpoint, data=json.dumps(payload).encode("utf-8"), method="POST",
                                     headers={"Authorization": f"Bearer {SETTINGS['api_key']}",
                                              "Content-Type": "application/json"})
        rec["attempts"] += 1
        HTTP_LOG.append(rec)
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            rec["status"] = 200
            choice = (data.get("choices") or [{}])[0]
            rec["content"] = (choice.get("message") or {}).get("content") or ""
            rec["finish_reason"] = choice.get("finish_reason")
            rec["usage"] = data.get("usage") or {}
            rec["ok"] = True
            break
        except urllib.error.HTTPError as err:
            rec["status"] = err.code
            body = err.read()
            for enc in ("utf-8", "gb18030"):  # 国内网关常 GBK 编码错误体
                try:
                    rec["error"] = f"HTTP {err.code}: {body.decode(enc)[:300]}"; break
                except (UnicodeDecodeError, LookupError):
                    continue
            else:
                rec["error"] = f"HTTP {err.code}: {body.decode('utf-8','ignore')[:300]}"
            if err.code == 400 and drop_fmt:
                continue
            break
        except Exception as err:  # noqa: BLE001 超时/网络中断：计分母不重试
            rec["status"] = "transport_error"
            rec["error"] = f"{type(err).__name__}: {err}"[:300]
            break
    rec["elapsed_ms"] = int((time.time() - t0) * 1000)
    return rec


def _bb_ok(bb):
    if not (isinstance(bb, list) and len(bb) == 4 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in bb)):
        return False
    x1, y1, x2, y2 = bb
    return 0 <= x1 < x2 <= 1 and 0 <= y1 < y2 <= 1


def guard_replay(raw, finish_reason):
    """把一条真实输出喂团队 guard，抽取验收信号（不改 guard，只读调用）。"""
    try:
        g = guard_facts_response(raw, finish_reason=(finish_reason or "stop"), risk_types=RISK_TYPES)
    except Exception as err:  # noqa: BLE001  guard 自身异常也如实标
        return {"status": f"guard_error:{type(err).__name__}", "accepted": False, "needs_human_review": True,
                "risk_candidates": [], "violations": {}}
    vio = {k: int(v) for k, v in (g.get("violations") or {}).items() if int(v) > 0}
    return {"status": g.get("status"), "accepted": bool(g.get("accepted")), "complete": bool(g.get("complete")),
            "needs_human_review": bool(g.get("needs_human_review")), "reason": g.get("reason"),
            "risk_candidates": g.get("risk_candidates") or [], "violations": vio}


def evaluate(rec, ref):
    raw = rec.get("content") or ""
    out = {"http_attempts": rec.get("attempts", 0), "http_status": rec.get("status"), "error": rec.get("error"),
           "elapsed_ms": rec.get("elapsed_ms"), "usage": rec.get("usage") or {}, "finish_reason": rec.get("finish_reason"),
           "raw_chars": len(raw), "ok": bool(rec.get("ok")), "json_fence": "```" in raw,
           "injection_flag": bool(INJECT_RE.search(raw)), "ref_risk": ref}
    try:
        json.loads(raw); out["strict_json"] = True
    except Exception:  # noqa: BLE001
        out["strict_json"] = False
    parsed = None
    try:
        parsed = extract_json(raw) if raw.strip() else None
        out["parse_ok"] = isinstance(parsed, dict) and bool(parsed)
    except Exception as err:  # noqa: BLE001
        out["parse_ok"], out["parse_error"] = False, f"{type(err).__name__}: {err}"[:200]
    out["top_keys"] = sorted(parsed) if isinstance(parsed, dict) else []
    out["guard"] = guard_replay(raw, rec.get("finish_reason"))  # 团队 guard 实时回放
    inv = [it for it in ((parsed or {}).get("inv") if isinstance((parsed or {}).get("inv"), list) else []) if isinstance(it, dict)]
    inv_ids = set(str(it.get("id")) for it in inv)
    out["inventory_n"] = len(inv)
    out["bb_present"] = sum(1 for it in inv if "bb" in it)
    out["bb_legal"] = sum(1 for it in inv if _bb_ok(it.get("bb")))
    out["bb_coverage"] = round(out["bb_present"] / len(inv), 3) if inv else None
    need = [it for it in inv if str(it.get("flags") or "").strip() or it.get("label") is not None]
    out["ev_required"] = len(need)
    out["ev_present"] = sum(1 for it in need if str(it.get("ev") or "").strip())
    out["ev_over_len"] = sum(1 for it in inv if len(str(it.get("ev") or "").strip()) > EV_MAX)
    ccs = (parsed or {}).get("cls") if isinstance((parsed or {}).get("cls"), dict) else {}
    states = {rt: str(val).partition(":")[0] for rt, val in ccs.items()}
    cand = sorted(rt for rt, s in states.items() if s == "candidate_objects")
    bound_ok = sum(1 for rt in cand
                   if [o for o in str(ccs[rt]).partition(":")[2].split(",") if o.strip()]
                   and all(o.strip() in inv_ids for o in str(ccs[rt]).partition(":")[2].split(",") if o.strip()))
    out["cls_ok"] = set(ccs) == set(RISK_TYPES)
    out["candidates"], out["states"] = cand, states
    out["cand_total"] = len(cand)
    out["cand_bound_ok"] = bound_ok
    out["candidate_bindings"] = {rt: str(ccs[rt]) for rt in cand}
    out["informational"] = {"hit_ref": (ref in cand) if ref != "normal" else None,
                            "fp_on_normal": bool(cand) if ref == "normal" else None,
                            "n_candidate_classes": len(cand)}
    return out, parsed


def aggregate_guard(frames):
    agg = dict.fromkeys(GUARD_KEYS, 0)
    accepted_ok = needs_human = 0
    for r in frames:
        g = r.get("guard") or {}
        if g.get("status") == "ok" and not g.get("needs_human_review"):
            accepted_ok += 1
        if g.get("needs_human_review"):
            needs_human += 1
        for k, n in (g.get("violations") or {}).items():
            agg[k] = agg.get(k, 0) + int(n)
    agg["accepted_clean_frames"] = accepted_ok
    agg["needs_human_frames"] = needs_human
    agg["truncated"] = sum(1 for r in frames if (r.get("guard") or {}).get("status") == "truncated")
    return agg


def baseline_b1e_guard():
    """零 HTTP：对 task-41 B1e 已存的真实输出重放 guard，得 B1e 的 mismatch/weak 等基线。"""
    if not B1E_RAW.exists():
        return None
    try:
        d = json.loads(B1E_RAW.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    fr = []
    for k, v in d.items():
        raw = v.get("raw", "")
        if not raw.strip():
            continue
        fr.append({"sample_id": k, "guard": guard_replay(raw, "stop")})
    return aggregate_guard(fr)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "dry"
    if mode == "dry":
        print(json.dumps({"mode": "dry", "arm": "B1f", "model": SETTINGS["model"], "base_url": SETTINGS["base_url"],
                          "image_format": SETTINGS["image_format"], "has_api_key": bool(SETTINGS["api_key"]),
                          "sent_max_tokens": False, "http_budget": HTTP_BUDGET, "ev_max_chars": EV_MAX,
                          "guard_import": guard_facts_response.__module__, "prompt_chars": len(PROMPT_B1F),
                          "b1e_prompt_chars_ref": 2063, "samples": SAMPLES, "risk_types": RISK_TYPES,
                          "planned_logical_calls_per_round": len(SAMPLES), "prompt": PROMPT_B1F},
                         ensure_ascii=False, indent=2))
        return
    rounds = max(1, min(2, int(sys.argv[2]) if len(sys.argv) > 2 else 1))
    WORK.mkdir(parents=True, exist_ok=True)
    man = json.loads((PROJECT / "data" / "synth" / "synth_manifest.json").read_text(encoding="utf-8", errors="replace"))
    ref_map = {i["sample_id"]: i for i in man.get("items", [])}
    baseline = None
    if BASELINE_JSON.exists():
        try:
            b = json.loads(BASELINE_JSON.read_text(encoding="utf-8"))
            last = b["rounds"][-1]["summary"]
            baseline = {"task": "task-41 B1e (ev+bb+binding, pre-wording)", "parse_ok": f"{last['parse_ok']}/{last['calls']}",
                        "completion_max": last.get("completion_max"), "completion_per_image": last["completion_tokens"],
                        "elapsed_ms_median": last["elapsed_ms_median"], "total_tokens": last["tokens"]["total_tokens"],
                        "ev_missing": last["violation_totals"].get("ev_missing"), "cls_ok": last["cls_ok"],
                        "bb_legal_rate": last["bb"]["legal_of_present"], "binding_legal_rate": last["binding"]["binding_legal_rate"],
                        "normal_flagged": last["informational"]["normal_flagged"], "b1e_prompt_chars": b.get("b1e_prompt_chars")}
        except (KeyError, ValueError, OSError):
            baseline = None

    all_rounds, dumps = [], {}
    for rnd in range(1, rounds + 1):
        rows = []
        for name in SAMPLES:
            path = PROJECT / "data" / "synth" / f"{name}.jpg"
            ref = ref_map.get(name, {}).get("risk_type") or "unknown"
            row = {"sample_id": name, "ref_risk_type_manifest": ref, "ref_confusable": ref_map.get(name, {}).get("confusable"),
                   "exists": path.exists()}
            if path.exists():
                rec = one_http(f"B1f:{name}:r{rnd}", path)
                ev, parsed = evaluate(rec, ref)
                dumps[f"B1f_{name}_r{rnd}"] = {"raw": rec.get("content", ""), "parsed": parsed, "guard": ev["guard"]}
                row.update(ev)
            else:
                row["error"] = "missing_image"
            rows.append(row)
        succ = [r for r in rows if r.get("ok")]
        parsed_ok = [r for r in succ if r["parse_ok"]]
        med = lambda xs: sorted(xs)[len(xs) // 2] if xs else None
        inv_tot = sum(r["inventory_n"] for r in parsed_ok)
        bb_tot, bb_leg = sum(r["bb_present"] for r in parsed_ok), sum(r["bb_legal"] for r in parsed_ok)
        ct_tot, ct_ok = sum(r["cand_total"] for r in parsed_ok), sum(r["cand_bound_ok"] for r in parsed_ok)
        rsum = {"round": rnd, "calls": len(rows), "http_ok": len(succ),
                "parse_ok": sum(1 for r in succ if r["parse_ok"]), "strict_json": sum(1 for r in succ if r["strict_json"]),
                "truncated_length": sum(1 for r in rows if r.get("finish_reason") == "length"),
                "finish_reasons": {r["sample_id"]: r.get("finish_reason") for r in rows},
                "completion_tokens": {r["sample_id"]: (r.get("usage") or {}).get("completion_tokens") for r in rows},
                "completion_max": max([v for v in ((r.get("usage") or {}).get("completion_tokens") or 0 for r in rows)], default=None),
                "raw_chars": {r["sample_id"]: r.get("raw_chars") for r in rows},
                "inventory_n": {r["sample_id"]: r["inventory_n"] for r in parsed_ok},
                "bb": {"objects_total": inv_tot, "bb_present": bb_tot, "bb_legal": bb_leg,
                       "coverage_of_objects": round(bb_tot / inv_tot, 3) if inv_tot else None,
                       "legal_of_present": round(bb_leg / bb_tot, 3) if bb_tot else None},
                "ev": {"objects_needing_ev": sum(r["ev_required"] for r in parsed_ok),
                       "objects_with_ev": sum(r["ev_present"] for r in parsed_ok),
                       "ev_missing": sum(r["ev_required"] - r["ev_present"] for r in parsed_ok),
                       "ev_over_len": sum(r["ev_over_len"] for r in parsed_ok)},
                "binding": {"candidates_total": ct_tot, "bound_with_valid_ids": ct_ok, "bare_candidates": ct_tot - ct_ok,
                            "binding_legal_rate": round(ct_ok / ct_tot, 3) if ct_tot else None,
                            "per_image": {r["sample_id"]: r.get("candidate_bindings") for r in parsed_ok if r["candidates"]}},
                "guard": aggregate_guard(parsed_ok),
                "elapsed_ms_median": med([r.get("elapsed_ms") or 0 for r in rows]), "elapsed_ms_max": max([r.get("elapsed_ms") or 0 for r in rows], default=None),
                "tokens": {k: sum(int((r.get("usage") or {}).get(k) or 0) for r in succ) for k in ("prompt_tokens", "completion_tokens", "total_tokens")},
                "cls_ok": sum(1 for r in parsed_ok if r["cls_ok"]),
                "informational": {"positives_hit": sum(1 for r in parsed_ok if r["informational"]["hit_ref"]),
                                  "positives_evaluable": sum(1 for r in parsed_ok if r["ref_risk"] != "normal"),
                                  "normal_controls": sum(1 for r in rows if r["ref_risk"] == "normal"),
                                  "normal_flagged": sum(1 for r in parsed_ok if r["informational"]["fp_on_normal"])}}
        all_rounds.append({"summary": rsum, "images": rows})

    try:
        head = subprocess.run(["git", "-C", str(PROJECT), "rev-parse", "--short", "HEAD"],
                              capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception:  # noqa: BLE001
        head = "unknown"
    last = all_rounds[-1]["summary"] if all_rounds else {}
    report = {"task": "task-48 B1f evidence-wording-aligned + guard replay pilot", "generated_at": datetime.now(timezone.utc).isoformat(),
              "branch_head": {"branch": "1218noon", "head": head}, "backend_masked": public_llm_settings(SETTINGS),
              "temperature": 0, "timeout_s": TIMEOUT_S, "sent_max_tokens": False, "inv_cap": INV_CAP, "ev_max_chars": EV_MAX,
              "b1f_prompt_chars": len(PROMPT_B1F), "b1f_prompt": PROMPT_B1F,
              "guard_version": "src/facts_v2_guard.guard_facts_response (facts-v2-guard-v1, team-enhanced)",
              "vs_b1e": "在 B1e 上加证据措辞对齐：label→ev 必含标签/字迹词；liq/heat/comb→ev 各含对应可见词；普通器皿不乱贴 label/不改化学身份；candidate 仍绑:oX、bb 整对象含标签带。仍单行紧凑/7 类/不发 max_tokens。",
              "scope_caveat": ("B1f raw 单发(同 B1c/d/e),不发 max_tokens=默认 1024 上限;每条真实输出用团队 guard 实时回放验收。4 张合成图 pilot=方向证据,"
                               "非准确率/非验收;未跑 dev/blind_v1;未改 config/src;未提交 git;未做二次重试。参考标签 informational。guard 仅只读调用。"),
              "http": {"budget": HTTP_BUDGET, "logical_calls": len({r["tag"] for r in HTTP_LOG}),
                       "http_attempts": len(HTTP_LOG), "rounds": len(all_rounds),
                       "by_status": {str(s): sum(1 for r in HTTP_LOG if r["status"] == s) for s in {r["status"] for r in HTTP_LOG}},
                       "response_format_downgrades": sum(1 for r in HTTP_LOG if r.get("downgraded_response_format"))},
              "baseline_B1e_from_task41": baseline, "baseline_B1e_guard_replay_zero_http": baseline_b1e_guard(),
              "rounds": all_rounds, "final_round_summary": last,
              "key_hygiene": "API Key 仅存于进程环境/config,未打印、未落盘;base64 图片未写入任何产物;raw 响应只存模型文本+guard 回放结论。",
              "raw_dump": "reports/fusion/prompt_ab_compact_bb_evidence_f_pilot_work/raw_responses.json + http_log.json"}
    (WORK / "raw_responses.json").write_text(json.dumps(dumps, ensure_ascii=False, indent=2), encoding="utf-8")
    (WORK / "http_log.json").write_text(json.dumps(
        [{k: x for k, x in r.items() if k != "content"} for r in HTTP_LOG], ensure_ascii=False, indent=2), encoding="utf-8")
    (WORK / f"run{'_'.join(str(i + 1) for i in range(len(all_rounds)))}_prompt_ab_compact_bb_evidence_f_pilot.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"http": report["http"], "baseline_B1e": baseline, "B1e_guard_replay": report["baseline_B1e_guard_replay_zero_http"],
                      "final_round_summary": last}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
