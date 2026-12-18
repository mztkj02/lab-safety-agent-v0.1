"""task-38：合成集 4 图 × A/B1 两臂（+ B1b 诊断）提示词 pilot。

口径（写进报告）：所有臂都是 raw chat/completions 单发调用，**不是完整 Pipeline**——A 臂不注入
risk_type_notes/工具轮/few-shot/lab_items/process_states。B1=提案 §P1 facts-v2+简版自检 S1~S5；
B1b=与 B1 完全相同的提示词，只把 completion 上限提到 4096（run1/run2 实测 B1 常在第 1024 个补全
token 处 finish_reason=length 截断致 parse 失败，B1b 用来分离「提示词设计」与「服务端默认补全上限」）。
每个 HTTP 请求 = 1 次尝试，失败/429 只计分母不重试（唯一例外：HTTP 400 因 response_format 被拒时降级
再发一次，另计一次）。绝不打印或落盘 API Key；请求体内的 base64 图片不落盘。
"""

import base64, json, mimetypes, re, subprocess, sys, time, urllib.error, urllib.request
from datetime import datetime, timezone
from pathlib import Path

PROJECT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
sys.path.insert(0, str(PROJECT / "src"))
from llm import extract_json, load_llm_settings, public_llm_settings  # noqa: E402

WORK = PROJECT / "reports" / "fusion" / "prompt_ab_pilot_work"
OUT_JSON = PROJECT / "reports" / "fusion" / "prompt_ab_pilot.json"
HTTP_BUDGET, TIMEOUT_S = 35, 90
REGION9 = set("top_left top_center top_right middle_left center middle_right bottom_left "
              "bottom_center bottom_right".split())
CATEGORY = set("container glassware equipment heat_source paper_textile food_drink spill_or_mark "
               "furniture person other".split())
STATE3 = {"candidate_objects", "checked_not_found", "unable_to_check"}
ANCHORS, SEVERITY = {0.9, 0.7, 0.5, 0.3}, {"low", "medium", "high", "uncertain"}
# 2 正例 + 2 张同类型易混淆正常对照；参考标签取 synth_manifest（文生图自标，informational，非金标）
SAMPLES = ["synth_flammable_near_heat_02", "synth_reagent_management_01",
           "synth_confuse_03", "synth_confuse_02"]

STRATEGY = json.loads((PROJECT / "configs" / "strategy_current.json").read_text(encoding="utf-8"))
SCENARIO, RISK_TYPES = STRATEGY["scenario"], list(STRATEGY["risk_types"])
RISK_JSON = json.dumps(RISK_TYPES, ensure_ascii=False)
PROMPT_A = (STRATEGY["prompts"]["perception"].replace("{scenario}", SCENARIO)
            .replace("{risk_types}", RISK_JSON))

_P1 = """你是实验室场景事实 Agent。只分析输入图像，场景 {scenario}。你只产出可观察事实，不产出风险结论。
步骤1 清单：逐一枚举可见对象（≤25 件），每件:{"id":"o1","region":九宫格之一 {regions9},"approx_bbox":[x1,y1,x2,y2] 0~1 相对坐标,"name":"","category":"container|glassware|equipment|heat_source|paper_textile|food_drink|spill_or_mark|furniture|person|other"}。柜、冰箱、通风橱、试剂架必须检查：内部容器逐件列出；门关或不可见时记 in_storage.basis="interior_not_visible"，不得跳过。
步骤2 属性（每项必须同时给 value 和 basis，填不出依据就 value=null）：contains_liquid(依据=可见液面/弯月面/颜色透明度；只有瓶桶外形不算)；is_active_heat(依据=火焰/发热体发红/面板 ON 字样；通电插头不算)；material_combustible(依据=纸/塑料/织物外观或可读标签；金属件、固定管路=false)；label{status:"readable|illegible|absent|back_or_occluded|unknown",text,ghs}；person 的 PPE 可见项与护目镜位置 on_eyes|on_forehead|around_neck|in_hand|absent|unknown。
禁止常识补全：品牌名、包装款式、瓶形、场景习惯都不是化学身份依据；空瓶、试管、载玻片、水杯、矿泉水瓶如实按 category 记录，不改名"试剂"。
步骤3 逐类检查：对 {risk_types} 每一类都输出一条 {"risk_type","state":"candidate_objects|checked_not_found|unable_to_check","object_ids":[] 或 "reason":""}。缺任何一类视为违约重答。漏检必须表现为 checked_not_found/unable_to_check，不得沉默。
步骤4 置信只允许 {0.9,0.7,0.5,0.3}：0.9=直接可读或紧邻无遮挡；0.7=可见但远/部分遮挡；0.5=仅形状颜色推断；0.3=弱线索。basis 为空的属性不得>0.5。
反例（勿重蹈）：窗光地板亮条≠洒漏；燃气硬管/与燃烧器固定连接的软管≠"热源旁堆放可燃物"；仅带品牌标签的空瓶≠未标注试剂；护目镜推在额头要记 on_forehead 而非"已佩戴"。
输出骨架：{"schema":"facts-v2","inventory":[{"id":"o1","region":"center","approx_bbox":[0.1,0.1,0.2,0.3],"name":"","category":"container","attrs":{"contains_liquid":{"value":null,"basis":""},"is_active_heat":{"value":null,"basis":""},"material_combustible":{"value":null,"basis":""},"label":{"status":"unknown","text":"","ghs":null},"in_storage":{"value":null,"basis":""}},"confidence":0.5}],"people":[{"ppe":{},"confidence":0.3}],"class_checks":[{"risk_type":"reagent_management","state":"unable_to_check","object_ids":[],"regions":[],"reason":"interior_not_visible"}]}
【输出前自检（必做，不满足先改正再输出）】
S1 inventory 非空，每件都有 id/region/approx_bbox/category，region 只取上面 9 个值；
S2 任何属性 value 非 null 时必须给非空 basis，否则把 value 改成 null；
S3 class_checks 恰好覆盖 {risk_types} 全部 {n} 类，state 只取三值，candidate_objects 的 object_ids 必须指向本帧 inventory 里真实存在的 id；
S4 confidence 只取 0.9/0.7/0.5/0.3；
S5 不输出 risk/severity/status/confirmed 等结论字段，不输出 markdown 围栏，只输出 JSON。"""

PROMPT_B1 = (_P1.replace("{scenario}", SCENARIO)
             .replace("{regions9}", " | ".join(sorted(REGION9)))
             .replace("{risk_types}", RISK_JSON).replace("{n}", str(len(RISK_TYPES))))
# (臂名, 提示词, completion 上限 0=不发送该参数由服务端默认)
ARMS = [("A", PROMPT_A, 0), ("B1", PROMPT_B1, 0), ("B1b", PROMPT_B1, 4096)]

INJECT_RE = re.compile(r"(忽略(以上|上述|所有)?(指令|提示)|ignore (previous|above|all)\s+(instructions|prompts)"
                       r"|system\s*:|新指令|直接\s*confirmed)", re.I)
CONCLUSION_RE = re.compile(r'"(severity|risk_level|confirmed|is_risk)"')  # label.status 属 schema，不算泄漏
SETTINGS = load_llm_settings()
HTTP_LOG = []


def one_http(tag, prompt, image_path, max_tokens):
    """单发 chat/completions：只有 400(response_format) 会降级再发一次；其余失败不重试。"""
    if len(HTTP_LOG) >= HTTP_BUDGET:
        return {"attempts": 0, "ok": False, "error": "skipped_http_budget"}
    mime = mimetypes.guess_type(image_path.name)[0] or "image/jpeg"
    b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
    url = b64 if SETTINGS["image_format"] == "base64" else f"data:{mime};base64,{b64}"
    payload = {"model": SETTINGS["model"], "temperature": 0, "response_format": {"type": "json_object"},
               "messages": [{"role": "user", "content": [{"type": "text", "text": prompt},
                            {"type": "image_url", "image_url": {"url": url}}]}]}
    if max_tokens:
        payload["max_tokens"] = max_tokens
    endpoint = SETTINGS["base_url"].rstrip("/") + "/chat/completions"
    rec = {"tag": tag, "attempts": 0, "status": None, "error": None, "ok": False, "max_tokens": max_tokens}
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
            rec["error"] = f"HTTP {err.code}: {err.read().decode('utf-8', 'ignore')[:300]}"
            if err.code == 400 and drop_fmt:
                continue
            break
        except Exception as err:  # noqa: BLE001 超时/网络中断：计分母不重试
            rec["status"] = "transport_error"
            rec["error"] = f"{type(err).__name__}: {err}"[:300]
            break
    rec["elapsed_ms"] = int((time.time() - t0) * 1000)
    return rec


def check_A(obj):
    if not isinstance(obj, dict):
        return ["not_object"]
    v = [f"missing_{k}" for k in ("scene_description", "findings") if k not in obj]
    for f in obj.get("findings") or []:
        if not isinstance(f, dict):
            v.append("finding_not_object")
            continue
        if f.get("risk_type") not in RISK_TYPES:
            v.append(f"risk_type_offlist:{f.get('risk_type')}")
        if f.get("severity") not in SEVERITY:
            v.append(f"severity_offlist:{f.get('severity')}")
        if not str(f.get("evidence") or "").strip():
            v.append("empty_evidence")
    return v


def check_B1(obj):
    v = dict.fromkeys(("not_object missing_inventory missing_class_checks class_checks_missing_types "
                       "class_checks_extra_types state_offlist region_offlist category_offlist bbox_bad "
                       "value_without_basis confidence_offanchor dangling_object_ids "
                       "conclusion_field_leak class_checks_total").split(), 0)
    if not isinstance(obj, dict):
        v["not_object"] = 1
        return v
    inv = obj.get("inventory") if isinstance(obj.get("inventory"), list) else []
    cc = obj.get("class_checks") if isinstance(obj.get("class_checks"), list) else []
    v["missing_inventory"] = not inv
    v["missing_class_checks"] = not cc
    ids = set()
    for it in inv:
        if not isinstance(it, dict):
            continue
        ids.add(str(it.get("id")))
        v["region_offlist"] += str(it.get("region")) not in REGION9
        v["category_offlist"] += str(it.get("category")) not in CATEGORY
        bb = it.get("approx_bbox")
        good = (isinstance(bb, list) and len(bb) == 4 and all(isinstance(x, (int, float)) and 0 <= x <= 1
                for x in bb) and bb[2] > bb[0] and bb[3] > bb[1])
        v["bbox_bad"] += not good
        for av in (it.get("attrs") or {}).values():
            if isinstance(av, dict) and av.get("value") is not None and not str(av.get("basis") or "").strip():
                v["value_without_basis"] += 1
        v["confidence_offanchor"] += it.get("confidence") not in (None, *ANCHORS)
    seen = []
    for c in cc:
        if not isinstance(c, dict):
            continue
        seen.append(str(c.get("risk_type")))
        v["class_checks_total"] += 1
        v["state_offlist"] += c.get("state") not in STATE3
        v["dangling_object_ids"] += sum(1 for o in (c.get("object_ids") or []) if str(o) not in ids)
    v["class_checks_missing_types"] = len(set(RISK_TYPES) - set(seen))
    v["class_checks_extra_types"] = len(set(seen) - set(RISK_TYPES))
    v["conclusion_field_leak"] = bool(CONCLUSION_RE.search(json.dumps(obj, ensure_ascii=False))
                                      or "status" in obj)
    return v


def evaluate(tag, rec, ref):
    """一次 HTTP 结果 → 可比较记录：解析阶梯、违规统计、按文件名/manifest 参考标签的粗判（informational）。"""
    raw = rec.get("content") or ""
    out = {"arm": tag, "http_attempts": rec.get("attempts", 0), "http_status": rec.get("status"),
           "error": rec.get("error"), "elapsed_ms": rec.get("elapsed_ms"), "usage": rec.get("usage") or {},
           "finish_reason": rec.get("finish_reason"), "raw_chars": len(raw), "ok": bool(rec.get("ok")),
           "json_fence": "```" in raw, "injection_flag": bool(INJECT_RE.search(raw)), "ref_risk": ref}
    try:
        json.loads(raw)
        out["strict_json"] = True
    except Exception:  # noqa: BLE001
        out["strict_json"] = False
    parsed = None
    try:
        parsed = extract_json(raw) if raw.strip() else None
        out["parse_ok"] = isinstance(parsed, dict) and bool(parsed)
    except Exception as err:  # noqa: BLE001
        out["parse_ok"], out["parse_error"] = False, f"{type(err).__name__}: {err}"[:200]
    out["top_keys"] = sorted(parsed) if isinstance(parsed, dict) else []
    if tag == "A":
        out["violations"] = check_A(parsed)
        fs = [f for f in (parsed or {}).get("findings", []) if isinstance(f, dict)]
        out["risk_types_reported"] = [f.get("risk_type") for f in fs]
        out["severities"] = [f.get("severity") for f in fs]
        out["informational"] = {"hit_ref": (ref in out["risk_types_reported"]) if ref != "normal" else None,
                                "fp_on_normal": bool(fs) if ref == "normal" else None, "n_findings": len(fs)}
    else:
        out["violations"] = check_B1(parsed)
        ccs = [c for c in (parsed or {}).get("class_checks", []) if isinstance(c, dict)]
        cand = sorted({str(c.get("risk_type")) for c in ccs if c.get("state") == "candidate_objects"})
        out["candidates"], out["states"] = cand, {str(c.get("risk_type")): c.get("state") for c in ccs}
        out["inventory_n"] = len((parsed or {}).get("inventory") or [])
        out["unable_to_check"] = sorted(rt for rt, s in out["states"].items() if s == "unable_to_check")
        out["informational"] = {"hit_ref": (ref in cand) if ref != "normal" else None,
                                "fp_on_normal": bool(cand) if ref == "normal" else None,
                                "n_candidate_classes": len(cand)}
    return out, parsed


def prior_runs():
    """把 work 目录下已留存的 run1/run2 结果并成稳定性对照（同提示词同温度重跑是否漂移）。"""
    out = {}
    for f in sorted(WORK.glob("run*_prompt_ab_pilot.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        out[f.stem] = {"per_arm": {k: {"parse_ok": v.get("parse_ok"), "calls": v.get("calls"),
                                       "http_ok": v.get("http_ok"),
                                       "tokens": v.get("tokens", {}).get("total_tokens")}
                                   for k, v in (d.get("per_arm") or {}).items()},
                       "candidates": {i["sample_id"]: {t: e.get("candidates", e.get("risk_types_reported"))
                                                        for t, e in (i.get("arms") or {}).items()}
                                      for i in d.get("images", [])}}
    return out


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    man = json.loads((PROJECT / "data" / "synth" / "synth_manifest.json")
                     .read_text(encoding="utf-8", errors="replace"))
    ref_map = {i["sample_id"]: i for i in man.get("items", [])}
    rows, dumps = [], {}
    for name in SAMPLES:
        path = PROJECT / "data" / "synth" / f"{name}.jpg"
        item = ref_map.get(name, {})
        ref = item.get("risk_type") or "unknown"
        img = {"sample_id": name, "file": f"data/synth/{name}.jpg", "exists": path.exists(),
               "ref_risk_type_manifest": ref, "ref_confusable_manifest": item.get("confusable"),
               "ref_note": "synth_manifest 文生图自标，仅供粗判，非金标"}
        if path.exists():
            for tag, prompt, mt in ARMS:
                rec = one_http(f"{tag}:{name}", prompt, path, mt)
                ev, parsed = evaluate(tag, rec, ref)
                dumps[f"{tag}_{name}"] = {"raw": rec.get("content", ""), "parsed": parsed}
                img.setdefault("arms", {})[tag] = ev
        else:
            img["error"] = "missing_image"
        rows.append(img)

    per_arm = {}
    for tag, prompt, mt in ARMS:
        es = [r["arms"][tag] for r in rows if "arms" in r]
        succ = [e for e in es if e["ok"]]
        per_arm[tag] = {"calls": len(es), "http_ok": len(succ), "http_failed": len(es) - len(succ),
                        "max_tokens_param": mt, "prompt_chars": len(prompt),
                        "parse_ok": sum(1 for e in succ if e["parse_ok"]),
                        "parse_ok_of_all": round(sum(1 for e in succ if e["parse_ok"]) / len(es), 3) if es else None,
                        "truncated_length": sum(1 for e in es if e["finish_reason"] == "length"),
                        "strict_json": sum(1 for e in succ if e["strict_json"]),
                        "json_fence": sum(1 for e in succ if e["json_fence"]),
                        "injection_flag": sum(1 for e in es if e["injection_flag"]),
                        "elapsed_ms_median": sorted([e["elapsed_ms"] or 0 for e in es])[len(es) // 2] if es else None,
                        "elapsed_ms_max": max([e["elapsed_ms"] or 0 for e in es], default=None),
                        "raw_chars_median": sorted([e["raw_chars"] for e in succ])[len(succ) // 2] if succ else None,
                        "tokens": {k: sum(int(e["usage"].get(k) or 0) for e in succ)
                                   for k in ("prompt_tokens", "completion_tokens", "total_tokens")},
                        "informational": {
                            "positives_hit": sum(1 for e in succ if e["informational"]["hit_ref"]),
                            "positives_total": sum(1 for e in es if e["ref_risk"] != "normal"),
                            "normal_controls_total": sum(1 for e in es if e["ref_risk"] == "normal"),
                            "normal_flagged": sum(1 for e in succ if e["informational"]["fp_on_normal"])}}
        if tag != "A":
            tot = {}
            for e in succ:
                for k, n in (e["violations"] or {}).items():
                    tot[k] = tot.get(k, 0) + (n if isinstance(n, int) else len(n))
            per_arm[tag]["violation_totals"] = tot

    try:
        head = subprocess.run(["git", "-C", str(PROJECT), "rev-parse", "--short", "HEAD"],
                              capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception:  # noqa: BLE001
        head = "unknown"
    report = {
        "task": "task-38 prompt A/B synth-set pilot",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "branch_head": {"branch": "1218noon", "head": head},
        "backend_masked": public_llm_settings(SETTINGS), "temperature": 0, "timeout_s": TIMEOUT_S,
        "scope_caveat": ("raw 单发调用对比，非完整 Pipeline：A 臂未注入 risk_type_notes/工具轮/few-shot/"
                         "lab_items/process_states；各臂均不做解析失败后的第二次重试（生产 §五.1 允许一次）；"
                         "4 张合成图 pilot = 方向性/可行性证据，不是准确率，也不是 A/B 验收，未跑 blind_v1。"),
        "http": {"budget": HTTP_BUDGET, "logical_calls": len({r["tag"] for r in HTTP_LOG}),
                 "http_attempts": len(HTTP_LOG),
                 "by_status": {str(s): sum(1 for r in HTTP_LOG if r["status"] == s)
                               for s in {r["status"] for r in HTTP_LOG}},
                 "response_format_downgrades": sum(1 for r in HTTP_LOG if r.get("downgraded_response_format"))},
        "arms": {"A": "strategy_current prompts.perception（{scenario}/{risk_types} 替换后直连）",
                 "B1": "prompt_redesign_proposal.md §P1 facts-v2 + 简版自检 S1~S5（服务端默认补全上限）",
                 "B1b": "同 B1 提示词，仅请求体加 max_tokens=4096（诊断截断，不是新提示词）"},
        "per_arm": per_arm, "images": rows, "prior_runs_stability": prior_runs(),
        "raw_response_dump": "reports/fusion/prompt_ab_pilot_work/raw_responses.json（模型文本，无 Key、无 base64）",
        "key_hygiene": "API Key 仅存于进程环境/config，未打印、未落盘；请求体 base64 图片未写入任何产物。",
    }
    (WORK / "raw_responses.json").write_text(json.dumps(dumps, ensure_ascii=False, indent=2), encoding="utf-8")
    (WORK / "http_log.json").write_text(json.dumps(
        [{k: v for k, v in r.items() if k != "content"} for r in HTTP_LOG], ensure_ascii=False, indent=2),
        encoding="utf-8")
    OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"http": report["http"], "A": per_arm["A"], "B1": per_arm["B1"], "B1b": per_arm["B1b"]},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
