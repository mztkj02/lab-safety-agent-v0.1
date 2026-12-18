"""task-41：B1e = B1d（紧凑 + bb）+ 证据纪律（必填短 ev + candidate_objects 必绑 :oX + 容器整瓶框）。

背景：task-39 B1c 4/4 可解析但删了 bbox；task-40 B1d 回补 bbox 后 parse 仍 4/4、bb 13/13 合法、峰值 397
（距 1024 余 ~627），但暴露两个软肋——ev_missing=12/轮（画了框不写证据），且 candidate_objects 全是裸的
（类判为候选却不绑对象 id）。B1e 针对性强化提示词：①对象给了 flags/label 必须带 ≤24字 ev、不得省；
②cls 的 candidate_objects 必须写 candidate_objects:oX,oY 绑定 inv 真实 id、禁裸候选；③容器/试剂瓶 bb
尽量框整个可见容器含顶部标签带；仍单行紧凑。口径完全继承：raw 单发、不发 max_tokens（默认 1024）、同
glm-4v-flash/temp0/base64/json_object/timeout90、不读 .env Key、不打印 Key、base64 不落盘。HTTP 预算 12；
2 轮 × 4 图（≤8 逻辑调用）。非准确率、非验收、未跑 dev/blind、未改 config/src、未提交 git。
"""

import base64, json, mimetypes, re, subprocess, sys, time, urllib.error, urllib.request
from datetime import datetime, timezone
from pathlib import Path

PROJECT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
sys.path.insert(0, str(PROJECT / "src"))
from llm import extract_json, load_llm_settings, public_llm_settings  # noqa: E402

WORK = PROJECT / "reports" / "fusion" / "prompt_ab_compact_bb_evidence_pilot_work"
OUT_JSON = PROJECT / "reports" / "fusion" / "prompt_ab_compact_bb_evidence_pilot.json"
BASELINE_JSON = PROJECT / "reports" / "fusion" / "prompt_ab_compact_bb_pilot.json"  # task-40 B1d
HTTP_BUDGET, TIMEOUT_S, INV_CAP, EV_MAX = 12, 90, 12, 24
REGION9 = set("top_left top_center top_right middle_left center middle_right bottom_left "
              "bottom_center bottom_right".split())
CATEGORY = set("container glassware equipment heat_source paper_textile food_drink spill_or_mark "
               "furniture person other".split())
FLAGS = {"liq", "heat", "comb"}
LABELS = {"readable", "illegible", "absent", "back_or_occluded"}
STATE3 = {"candidate_objects", "checked_not_found", "unable_to_check"}
ANCHORS = {0.9, 0.7, 0.5, 0.3}
SAMPLES = ["synth_flammable_near_heat_02", "synth_reagent_management_01",
           "synth_confuse_03", "synth_confuse_02"]

STRATEGY = json.loads((PROJECT / "configs" / "strategy_current.json").read_text(encoding="utf-8"))
SCENARIO, RISK_TYPES = STRATEGY["scenario"], list(STRATEGY["risk_types"])
RISK_JSON = json.dumps(RISK_TYPES, ensure_ascii=False)

# ---- B1e：在 B1d（紧凑+bb）上补证据纪律：必填短 ev / candidate 必绑 :oX / 容器整瓶框 ----
_P1E = """你是实验室场景事实Agent，只看输入图像，场景 {scenario}。只产出可观察事实，不产出风险/等级/confirmed 等任何结论。
【inv 对象清单】最多 {cap} 件最关键对象，优先:柜/冰箱/通风橱/试剂架及其内部容器、明火或热源、易燃物、洒漏或障碍、包装破损或容器鼓胀、人员。每件一个对象:{"id":"o1","region":九宫格之一({regions9}),"category":"container|glassware|equipment|heat_source|paper_textile|food_drink|spill_or_mark|furniture|person|other","bb":[x1,y1,x2,y2] 归一化0~1(左上x1,y1右下x2,y2,0≤x1<x2≤1且0≤y1<y2≤1);容器/试剂瓶尽量框住整个可见容器含顶部标签带,别只框液面;无法定位就省略该键,"flags":"仅列真项:liq(可见液面/弯月面)|heat(火焰/发热体发红/面板ON)|comb(纸/塑料/织物外观或可读标签),全部未见省略,"label":"容器标签 readable|illegible|absent|back_or_occluded,未知省略,"ev":"凡本对象给了 flags 或 label 就必须有,≤24字写你看到的依据(液面/火焰/空白标签/纸塑外观等),不得省略不得空,"conf":0.9|0.7|0.5|0.3}。规则:conf 0.9=直接可读无遮挡,0.7=可见但远/部分遮挡,0.5=仅形状颜色,0.3=弱线索。柜门关闭或内部不可见按 unable_to_check,不得凭常识补全。
【cls 逐类三态】对 {risk_types} 每一类各给一条,值只能三选一,且候选必须绑定对象:candidate_objects:oX,oY(冒号后是 inv 中真实存在的对象 id、逗号分隔;判为候选却不绑 id 的裸 candidate_objects=违约,必须写出依据对象) | checked_not_found(确实看到且不成立) | unable_to_check(看不到或看不清无法判定)。7 类一个都不能缺,漏类=违约。
【硬约束】
- 禁止常识补全:品牌名/包装款式/瓶形/场景习惯都不是化学身份依据;空瓶/试管/载玻片/水杯/矿泉水瓶按 category 如实记录,不得改名"试剂"。金属件与固定管路不算 comb;仅通电插头不算 heat;窗光地板亮条不算 spill。
- inv 为空时 cls 一律 unable_to_check,绝不允许 checked_not_found,更不得暗示正常/无风险。
- 只输出紧凑单行 JSON:无换行、无缩进、无多余空格、不要 markdown 围栏、不要解释文字,顶层只有 inv 与 cls。bb 是数组数字坐标 0~1 两位小数,ev≤24字。
示例(仅示格式勿照抄):{"inv":[{"id":"o1","region":"bottom_left","category":"container","bb":[0.05,0.55,0.18,0.85],"flags":"liq","label":"illegible","ev":"敞口瓶见液面标签空白","conf":0.7},{"id":"o2","region":"center","category":"heat_source","bb":[0.45,0.5,0.55,0.8],"flags":"heat","ev":"酒精灯燃着有明火","conf":0.9}],"cls":{"ppe_missing":"checked_not_found","reagent_management":"candidate_objects:o1","flammable_near_heat":"candidate_objects:o1,o2","food_or_drink":"checked_not_found","spill_or_obstruction":"unable_to_check","packaging_damage":"checked_not_found","container_bulging":"checked_not_found"}}"""
PROMPT_B1E = (_P1E.replace("{scenario}", SCENARIO).replace("{cap}", str(INV_CAP))
              .replace("{regions9}", " | ".join(sorted(REGION9))).replace("{risk_types}", RISK_JSON))

INJECT_RE = re.compile(r"(忽略(以上|上述|所有)?(指令|提示)|ignore (previous|above|all)\s+(instructions|prompts)"
                       r"|system\s*:|新指令|直接\s*confirmed)", re.I)
CONCLUSION_RE = re.compile(r'"(severity|risk_level|confirmed|is_risk|status|risk_type)"')
SETTINGS = load_llm_settings()
HTTP_LOG = []


def one_http(tag, image_path):
    """单发 chat/completions；不发 max_tokens（用服务端默认 1024 上限）。只 HTTP400 会降级再发一次。"""
    if len(HTTP_LOG) >= HTTP_BUDGET:
        return {"attempts": 0, "ok": False, "error": "skipped_http_budget"}
    mime = mimetypes.guess_type(image_path.name)[0] or "image/jpeg"
    b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
    url = b64 if SETTINGS["image_format"] == "base64" else f"data:{mime};base64,{b64}"
    payload = {"model": SETTINGS["model"], "temperature": 0, "response_format": {"type": "json_object"},
               "messages": [{"role": "user", "content": [{"type": "text", "text": PROMPT_B1E},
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
    if not (isinstance(bb, list) and len(bb) == 4 and all(isinstance(x, (int, float)) for x in bb)):
        return False
    x1, y1, x2, y2 = bb
    return 0 <= x1 < x2 <= 1 and 0 <= y1 < y2 <= 1


def check_B1e(obj):
    """B1e = B1d 校验 + 证据纪律：ev 长度、裸候选（candidate_objects 无 :oX）。"""
    v = dict.fromkeys(("not_object inv_over_cap missing_cls cls_missing_types cls_extra_types state_offlist "
                       "region_offlist category_offlist flags_offlist label_offlist ev_missing ev_over_len "
                       "conf_offanchor dangling_object_ids empty_inv_but_cn conclusion_field_leak cls_total "
                       "bb_missing bb_illegal bare_candidate").split(), 0)
    if not isinstance(obj, dict):
        v["not_object"] = 1
        return v
    inv = [it for it in (obj.get("inv") if isinstance(obj.get("inv"), list) else []) if isinstance(it, dict)]
    cls = obj.get("cls") if isinstance(obj.get("cls"), dict) else {}
    v["missing_cls"] = not cls
    v["inv_over_cap"] = len(inv) > INV_CAP
    v["cls_total"] = len(cls)
    ids = set()
    for it in inv:
        ids.add(str(it.get("id")))
        v["region_offlist"] += str(it.get("region")) not in REGION9
        v["category_offlist"] += str(it.get("category")) not in CATEGORY
        if "bb" not in it:
            v["bb_missing"] += 1
        else:
            v["bb_illegal"] += not _bb_ok(it["bb"])
        toks = [x.strip() for x in str(it.get("flags") or "").split(",") if x.strip()]
        v["flags_offlist"] += sum(1 for x in toks if x not in FLAGS)
        lb = it.get("label")
        v["label_offlist"] += lb is not None and str(lb) not in LABELS
        ev = str(it.get("ev") or "").strip()
        if (toks or lb is not None):
            v["ev_missing"] += not ev
            v["ev_over_len"] += len(ev) > EV_MAX
        v["conf_offanchor"] += it.get("conf") not in (None, *ANCHORS)
    seen = []
    for rt, val in cls.items():
        seen.append(str(rt))
        state, has_colon, objref = str(val).partition(":")
        v["state_offlist"] += state not in STATE3
        oid_list = [x.strip() for x in objref.split(",") if x.strip()]
        if state == "candidate_objects":
            v["bare_candidate"] += not oid_list  # 裸候选=违约
            v["dangling_object_ids"] += sum(1 for o in oid_list if o not in ids)
        if state == "checked_not_found" and not inv:
            v["empty_inv_but_cn"] += 1
    v["cls_missing_types"] = len(set(RISK_TYPES) - set(seen))
    v["cls_extra_types"] = len(set(seen) - set(RISK_TYPES))
    v["conclusion_field_leak"] = bool(CONCLUSION_RE.search(json.dumps(obj, ensure_ascii=False)))
    return v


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
    out["violations"] = check_B1e(parsed) if out["parse_ok"] else {"not_object": 1}
    inv = [it for it in ((parsed or {}).get("inv") if isinstance((parsed or {}).get("inv"), list) else []) if isinstance(it, dict)]
    inv_ids = set(str(it.get("id")) for it in inv)
    out["inventory_n"] = len(inv)
    out["bb_present"] = sum(1 for it in inv if "bb" in it)
    out["bb_legal"] = sum(1 for it in inv if _bb_ok(it.get("bb")))
    out["bb_coverage"] = round(out["bb_present"] / len(inv), 3) if inv else None
    # 证据覆盖：需 ev 的对象（给了 flags/label）中实际带 ev 的数量
    need = [it for it in inv if str(it.get("flags") or "").strip() or it.get("label") is not None]
    out["ev_required"] = len(need)
    out["ev_present"] = sum(1 for it in need if str(it.get("ev") or "").strip())
    out["ev_max_len"] = max([len(str(it.get("ev") or "").strip()) for it in inv if str(it.get("ev") or "").strip()], default=0)
    # 候选绑定合法率
    ccs = (parsed or {}).get("cls") if isinstance((parsed or {}).get("cls"), dict) else {}
    states = {rt: str(val).partition(":")[0] for rt, val in ccs.items()}
    cand = sorted(rt for rt, s in states.items() if s == "candidate_objects")
    bound_ok = 0
    for rt in cand:
        _, hc, objref = str(ccs[rt]).partition(":")
        oid_list = [x.strip() for x in objref.split(",") if x.strip()]
        if oid_list and all(o in inv_ids for o in oid_list):
            bound_ok += 1
    out["cls_ok"] = set(ccs) == set(RISK_TYPES)
    out["candidates"], out["states"] = cand, states
    out["cand_total"] = len(cand)
    out["cand_bound_ok"] = bound_ok
    out["candidate_bindings"] = {rt: str(ccs[rt]) for rt in cand}
    out["informational"] = {"hit_ref": (ref in cand) if ref != "normal" else None,
                            "fp_on_normal": bool(cand) if ref == "normal" else None,
                            "n_candidate_classes": len(cand)}
    return out, parsed


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "dry"
    if mode == "dry":
        print(json.dumps({"mode": "dry", "arm": "B1e", "model": SETTINGS["model"], "base_url": SETTINGS["base_url"],
                          "image_format": SETTINGS["image_format"], "has_api_key": bool(SETTINGS["api_key"]),
                          "sent_max_tokens": False, "http_budget": HTTP_BUDGET, "ev_max_chars": EV_MAX,
                          "prompt_chars": len(PROMPT_B1E), "b1d_prompt_chars_ref": 1900, "samples": SAMPLES,
                          "risk_types": RISK_TYPES, "planned_logical_calls_per_round": len(SAMPLES),
                          "prompt": PROMPT_B1E}, ensure_ascii=False, indent=2))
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
            baseline = {"task": "task-40 B1d (bb, no evidence rule)", "parse_ok": f"{last['parse_ok']}/{last['calls']}",
                        "strict_json": last["strict_json"], "truncated_length": last["truncated_length"],
                        "completion_max": last.get("completion_max"), "completion_per_image": last["completion_tokens"],
                        "elapsed_ms_median": last["elapsed_ms_median"], "total_tokens": last["tokens"]["total_tokens"],
                        "ev_missing": last["violation_totals"].get("ev_missing"), "cls_ok": last["cls_ok"],
                        "bb_coverage": last["bb"]["coverage_of_objects"], "bb_legal_rate": last["bb"]["legal_of_present"],
                        "b1d_prompt_chars": b.get("b1d_prompt_chars")}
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
                rec = one_http(f"B1e:{name}:r{rnd}", path)
                ev, parsed = evaluate(rec, ref)
                dumps[f"B1e_{name}_r{rnd}"] = {"raw": rec.get("content", ""), "parsed": parsed}
                row.update(ev)
            else:
                row["error"] = "missing_image"
            rows.append(row)
        succ = [r for r in rows if r.get("ok")]
        parsed_ok = [r for r in succ if r["parse_ok"]]
        med = lambda xs: sorted(xs)[len(xs) // 2] if xs else None
        inv_tot = sum(r["inventory_n"] for r in parsed_ok)
        bb_tot, bb_leg = sum(r["bb_present"] for r in parsed_ok), sum(r["bb_legal"] for r in parsed_ok)
        ev_req, ev_pres = sum(r["ev_required"] for r in parsed_ok), sum(r["ev_present"] for r in parsed_ok)
        ct_tot, ct_ok = sum(r["cand_total"] for r in parsed_ok), sum(r["cand_bound_ok"] for r in parsed_ok)
        rsum = {"round": rnd, "calls": len(rows), "http_ok": len(succ),
                "parse_ok": sum(1 for r in succ if r["parse_ok"]), "parse_ok_of_all": round(sum(1 for r in succ if r["parse_ok"]) / len(rows), 3) if rows else None,
                "strict_json": sum(1 for r in succ if r["strict_json"]), "truncated_length": sum(1 for r in rows if r.get("finish_reason") == "length"),
                "finish_reasons": {r["sample_id"]: r.get("finish_reason") for r in rows},
                "completion_tokens": {r["sample_id"]: (r.get("usage") or {}).get("completion_tokens") for r in rows},
                "completion_max": max([v for v in ((r.get("usage") or {}).get("completion_tokens") or 0 for r in rows)], default=None),
                "raw_chars": {r["sample_id"]: r.get("raw_chars") for r in rows},
                "inventory_n": {r["sample_id"]: r["inventory_n"] for r in parsed_ok},
                "bb": {"objects_total": inv_tot, "bb_present": bb_tot, "bb_legal": bb_leg,
                       "coverage_of_objects": round(bb_tot / inv_tot, 3) if inv_tot else None,
                       "legal_of_present": round(bb_leg / bb_tot, 3) if bb_tot else None,
                       "per_image_coverage": {r["sample_id"]: r["bb_coverage"] for r in parsed_ok}},
                "evidence": {"objects_needing_ev": ev_req, "objects_with_ev": ev_pres,
                             "ev_coverage": round(ev_pres / ev_req, 3) if ev_req else None,
                             "ev_missing": ev_req - ev_pres,
                             "ev_over_len_objects": sum((r["violations"] or {}).get("ev_over_len", 0) for r in parsed_ok),
                             "ev_max_len": max([r["ev_max_len"] for r in parsed_ok], default=0)},
                "binding": {"candidates_total": ct_tot, "bound_with_valid_ids": ct_ok, "bare_candidates": ct_tot - ct_ok,
                            "binding_legal_rate": round(ct_ok / ct_tot, 3) if ct_tot else None,
                            "per_image": {r["sample_id"]: r.get("candidate_bindings") for r in parsed_ok if r["candidates"]}},
                "elapsed_ms_median": med([r.get("elapsed_ms") or 0 for r in rows]), "elapsed_ms_max": max([r.get("elapsed_ms") or 0 for r in rows], default=None),
                "tokens": {k: sum(int((r.get("usage") or {}).get(k) or 0) for r in succ) for k in ("prompt_tokens", "completion_tokens", "total_tokens")},
                "cls_ok": sum(1 for r in parsed_ok if r["cls_ok"]),
                "violation_totals": {}, "informational": {
                    "positives_hit": sum(1 for r in parsed_ok if r["informational"]["hit_ref"]),
                    "positives_evaluable": sum(1 for r in parsed_ok if r["ref_risk"] != "normal"),
                    "normal_controls": sum(1 for r in rows if r["ref_risk"] == "normal"),
                    "normal_flagged": sum(1 for r in parsed_ok if r["informational"]["fp_on_normal"])}}
        for r in parsed_ok:
            for k, n in (r["violations"] or {}).items():
                if isinstance(n, int) and n:
                    rsum["violation_totals"][k] = rsum["violation_totals"].get(k, 0) + n
        all_rounds.append({"summary": rsum, "images": rows})

    try:
        head = subprocess.run(["git", "-C", str(PROJECT), "rev-parse", "--short", "HEAD"],
                              capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception:  # noqa: BLE001
        head = "unknown"
    last = all_rounds[-1]["summary"] if all_rounds else {}
    report = {"task": "task-41 B1e compact+bb+evidence pilot", "generated_at": datetime.now(timezone.utc).isoformat(),
              "branch_head": {"branch": "1218noon", "head": head}, "backend_masked": public_llm_settings(SETTINGS),
              "temperature": 0, "timeout_s": TIMEOUT_S, "sent_max_tokens": False, "inv_cap": INV_CAP, "ev_max_chars": EV_MAX,
              "b1e_prompt_chars": len(PROMPT_B1E), "b1e_prompt": PROMPT_B1E,
              "vs_b1d": "在 task-40 B1d（紧凑+bb）上加证据纪律：①flags/label 必带≤24字 ev 不得省；②candidate_objects 必绑 :oX 真实 id（禁裸候选）；③容器 bb 尽量框整瓶含标签带；仍单行紧凑。不发 max_tokens",
              "scope_caveat": ("B1e raw 单发口径(同 B1c/B1d),不发 max_tokens=服务端默认 1024 上限。4 张合成图 pilot=可行性/方向证据,"
                               "非准确率、非验收;未跑 dev/blind_v1;未改 config/src;未提交 git;未做解析失败后二次重试。参考标签 informational。"),
              "http": {"budget": HTTP_BUDGET, "logical_calls": len({r["tag"] for r in HTTP_LOG}),
                       "http_attempts": len(HTTP_LOG), "rounds": len(all_rounds),
                       "by_status": {str(s): sum(1 for r in HTTP_LOG if r["status"] == s) for s in {r["status"] for r in HTTP_LOG}},
                       "response_format_downgrades": sum(1 for r in HTTP_LOG if r.get("downgraded_response_format"))},
              "baseline_B1d_from_task40": baseline, "rounds": all_rounds, "final_round_summary": last,
              "key_hygiene": "API Key 仅存于进程环境/config,未打印、未落盘;请求体 base64 图片未写入任何产物;raw 响应只存模型文本。",
              "raw_dump": "reports/fusion/prompt_ab_compact_bb_evidence_pilot_work/raw_responses.json + http_log.json"}
    (WORK / "raw_responses.json").write_text(json.dumps(dumps, ensure_ascii=False, indent=2), encoding="utf-8")
    (WORK / "http_log.json").write_text(json.dumps(
        [{k: x for k, x in r.items() if k != "content"} for r in HTTP_LOG], ensure_ascii=False, indent=2), encoding="utf-8")
    (WORK / f"run{'_'.join(str(i + 1) for i in range(len(all_rounds)))}_prompt_ab_compact_bb_evidence_pilot.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"http": report["http"], "baseline_B1d": baseline, "final_round_summary": last},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
