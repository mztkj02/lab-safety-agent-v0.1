"""task-39：压缩版 B1c facts 提示词 pilot（目标：默认 1024 补全上限内 4/4 完整可解析）。

背景：task-38 的 B1(facts-v2) 在 4 图 parse_ok 3/4，唯一失败是 synth_reagent_management_01 每次在
1024 completion token 处 finish_reason=length 截断（4981 字符），synth_confuse_02 973 token 卡边——
glm-4v-flash 补全硬上限 1024，且 max_tokens=4096 被服务端 400(code 1210 [1,1024]) 拒绝，调大无解，
只能压输出形态。本脚本设计 B1c（单行紧凑 JSON + inventory≤12 + 只输为真属性+短证据 + class_checks
改 7 类映射），复用 task-38 同一 API 口径直连实测。

口径（写进报告）：raw chat/completions 单发、**不发 max_tokens**（就用服务端默认 1024 上限，正是要验
的目标）。同 glm-4v-flash / temp0 / base64 / response_format=json_object / timeout90，不 import .env Key、
不打印 Key。每个 HTTP=1 尝试；唯一例外 HTTP400(response_format) 降级再发一次另计。绝不落盘 base64。
HTTP 预算 18；最多 2 轮 × 4 图（每轮 4 逻辑调用）。非准确率、非验收、未跑 dev/blind_v1。
"""

import base64, json, mimetypes, re, subprocess, sys, time, urllib.error, urllib.request
from datetime import datetime, timezone
from pathlib import Path

PROJECT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
sys.path.insert(0, str(PROJECT / "src"))
from llm import extract_json, load_llm_settings, public_llm_settings  # noqa: E402

WORK = PROJECT / "reports" / "fusion" / "prompt_ab_compact_pilot_work"
OUT_JSON = PROJECT / "reports" / "fusion" / "prompt_ab_compact_pilot.json"
BASELINE_JSON = PROJECT / "reports" / "fusion" / "prompt_ab_pilot.json"
HTTP_BUDGET, TIMEOUT_S, INV_CAP = 18, 90, 12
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

# ---- B1c 压缩提示词（单行输出 / inventory≤12 / 仅真属性+短证据 / cls 7 类映射）----
_P1C = """你是实验室场景事实Agent，只看输入图像，场景 {scenario}。只产出可观察事实，不产出风险/等级/confirmed 等任何结论。
【inv 对象清单】最多 {cap} 件最关键对象，优先顺序:柜/冰箱/通风橱/试剂架及其内部容器、明火或热源、易燃物、洒漏或障碍、包装破损或容器鼓胀、人员。每件一个对象:{"id":"o1","region":九宫格之一({regions9}),"category":"container|glassware|equipment|heat_source|paper_textile|food_drink|spill_or_mark|furniture|person|other","flags":"仅列真项:liq(可见液面/弯月面)|heat(火焰/发热体发红/面板ON)|comb(纸/塑料/织物外观或可读标签)，全部未见就省略该键","label":"容器标签 readable|illegible|absent|back_or_occluded，未知就省略","ev":"≤40字可见依据","conf":0.9|0.7|0.5|0.3}。规则:flags 或 label 一旦给出就必须有非空 ev(0.9=直接可读无遮挡,0.7=可见但远/部分遮挡,0.5=仅形状颜色,0.3=弱线索;无 ev 的项 conf≤0.5)。柜门关闭或内部不可见时按 unable_to_check 处理,不得凭常识补全。
【cls 逐类三态】对 {risk_types} 每一类都给一条,值只能三选一:candidate_objects(可在值后加 :oX,oY 绑定 inv 中真实存在的 id) | checked_not_found(确实看到该场景且判定不成立) | unable_to_check(看不到或看不清,无法判定)。7 类一个都不能缺,漏类=违约。
【硬约束】
- 禁止常识补全:品牌名/包装款式/瓶形/场景习惯都不是化学身份依据;空瓶/试管/载玻片/水杯/矿泉水瓶按 category 如实记录,不得改名"试剂"。金属件与固定管路不算 comb;仅通电插头不算 heat;窗光地板亮条不算 spill。
- inv 为空时 cls 一律填 unable_to_check,绝不允许 checked_not_found(没对象可查=无法核验,不是"查过没有"),更不得暗示正常/无风险。
- 只输出紧凑单行 JSON:无换行、无缩进、无多余空格、不要 markdown 围栏、不要任何解释文字,顶层只有 inv 与 cls 两个键。
示例(仅示格式勿照抄内容):{"inv":[{"id":"o1","region":"center","category":"container","flags":"liq,comb","label":"illegible","ev":"敞口瓶见液面旁有纸巾","conf":0.7}],"cls":{"ppe_missing":"checked_not_found","reagent_management":"candidate_objects:o1","flammable_near_heat":"candidate_objects:o1","food_or_drink":"checked_not_found","spill_or_obstruction":"unable_to_check","packaging_damage":"checked_not_found","container_bulging":"checked_not_found"}}"""
PROMPT_B1C = (_P1C.replace("{scenario}", SCENARIO).replace("{cap}", str(INV_CAP))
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
               "messages": [{"role": "user", "content": [{"type": "text", "text": PROMPT_B1C},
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


def check_B1c(obj):
    """B1c 版 schema 校验：借用 check_B1 的判据，适配 inv/cls 新形态（cls 为 dict 映射）。"""
    v = dict.fromkeys(("not_object inv_over_cap missing_cls cls_missing_types cls_extra_types state_offlist "
                       "region_offlist category_offlist flags_offlist label_offlist ev_missing conf_offanchor "
                       "dangling_object_ids empty_inv_but_cn conclusion_field_leak cls_total").split(), 0)
    if not isinstance(obj, dict):
        v["not_object"] = 1
        return v
    inv = obj.get("inv") if isinstance(obj.get("inv"), list) else []
    cls = obj.get("cls") if isinstance(obj.get("cls"), dict) else {}
    v["missing_cls"] = not cls
    v["inv_over_cap"] = len(inv) > INV_CAP
    v["cls_total"] = len(cls)
    ids = set()
    for it in inv:
        if not isinstance(it, dict):
            continue
        ids.add(str(it.get("id")))
        v["region_offlist"] += str(it.get("region")) not in REGION9
        v["category_offlist"] += str(it.get("category")) not in CATEGORY
        fl = str(it.get("flags") or "")
        toks = [x.strip() for x in fl.split(",") if x.strip()]
        v["flags_offlist"] += sum(1 for x in toks if x not in FLAGS)
        lb = it.get("label")
        v["label_offlist"] += lb is not None and str(lb) not in LABELS
        if (toks or lb is not None) and not str(it.get("ev") or "").strip():
            v["ev_missing"] += 1
        v["conf_offanchor"] += it.get("conf") not in (None, *ANCHORS)
    seen = []
    for rt, val in cls.items():
        seen.append(str(rt))
        state, _, objref = str(val).partition(":")
        v["state_offlist"] += state not in STATE3
        for oid in [x.strip() for x in objref.split(",") if x.strip()]:
            v["dangling_object_ids"] += oid not in ids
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
    out["violations"] = check_B1c(parsed) if out["parse_ok"] else {"not_object": 1}
    ccs = (parsed or {}).get("cls") if isinstance((parsed or {}).get("cls"), dict) else {}
    states = {rt: str(val).partition(":")[0] for rt, val in ccs.items()}
    cand = sorted(rt for rt, s in states.items() if s == "candidate_objects")
    out["inventory_n"] = len((parsed or {}).get("inv") or [])
    out["cls_ok"] = set(ccs) == set(RISK_TYPES)
    out["candidates"], out["states"] = cand, states
    out["informational"] = {"hit_ref": (ref in cand) if ref != "normal" else None,
                            "fp_on_normal": bool(cand) if ref == "normal" else None,
                            "n_candidate_classes": len(cand)}
    return out, parsed


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "dry"
    if mode == "dry":
        print(json.dumps({"mode": "dry", "model": SETTINGS["model"], "base_url": SETTINGS["base_url"],
                          "image_format": SETTINGS["image_format"], "has_api_key": bool(SETTINGS["api_key"]),
                          "sent_max_tokens": False, "http_budget": HTTP_BUDGET, "prompt_chars": len(PROMPT_B1C),
                          "samples": SAMPLES, "risk_types": RISK_TYPES,
                          "planned_logical_calls_per_round": len(SAMPLES),
                          "prompt": PROMPT_B1C}, ensure_ascii=False, indent=2))
        return
    rounds = max(1, min(2, int(sys.argv[2]) if len(sys.argv) > 2 else 1))
    WORK.mkdir(parents=True, exist_ok=True)
    man = json.loads((PROJECT / "data" / "synth" / "synth_manifest.json").read_text(encoding="utf-8", errors="replace"))
    ref_map = {i["sample_id"]: i for i in man.get("items", [])}
    baseline = None
    if BASELINE_JSON.exists():
        try:
            b = json.loads(BASELINE_JSON.read_text(encoding="utf-8"))
            b1 = b["per_arm"]["B1"]
            baseline = {"parse_ok": f"{b1['parse_ok']}/{b1['calls']}", "elapsed_ms_median": b1["elapsed_ms_median"],
                        "total_tokens": b1["tokens"]["total_tokens"], "completion_tokens": b1["tokens"]["completion_tokens"],
                        "truncated_length": b1.get("truncated_length"),
                        "per_image": {i["sample_id"]: {"finish_reason": (i["arms"]["B1"] or {}).get("finish_reason"),
                                                       "completion_tokens": ((i["arms"]["B1"] or {}).get("usage") or {}).get("completion_tokens"),
                                                       "parse_ok": (i["arms"]["B1"] or {}).get("parse_ok")}
                                      for i in b.get("images", []) if "arms" in i and "B1" in (i.get("arms") or {})}}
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
                rec = one_http(f"B1c:{name}:r{rnd}", path)
                ev, parsed = evaluate(rec, ref)
                dumps[f"B1c_{name}_r{rnd}"] = {"raw": rec.get("content", ""), "parsed": parsed}
                row.update(ev)
            else:
                row["error"] = "missing_image"
            rows.append(row)
        succ = [r for r in rows if r.get("ok")]
        parsed_ok = [r for r in succ if r["parse_ok"]]
        med = lambda xs: sorted(xs)[len(xs) // 2] if xs else None
        rsum = {"round": rnd, "calls": len(rows), "http_ok": len(succ),
                "parse_ok": sum(1 for r in succ if r["parse_ok"]), "parse_ok_of_all": round(sum(1 for r in succ if r["parse_ok"]) / len(rows), 3) if rows else None,
                "strict_json": sum(1 for r in succ if r["strict_json"]), "truncated_length": sum(1 for r in rows if r.get("finish_reason") == "length"),
                "finish_reasons": {r["sample_id"]: r.get("finish_reason") for r in rows},
                "completion_tokens": {r["sample_id"]: (r.get("usage") or {}).get("completion_tokens") for r in rows},
                "raw_chars": {r["sample_id"]: r.get("raw_chars") for r in rows},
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
    report = {"task": "task-39 B1c compact prompt pilot", "generated_at": datetime.now(timezone.utc).isoformat(),
              "branch_head": {"branch": "1218noon", "head": head}, "backend_masked": public_llm_settings(SETTINGS),
              "temperature": 0, "timeout_s": TIMEOUT_S, "sent_max_tokens": False, "inv_cap": INV_CAP,
              "b1c_prompt_chars": len(PROMPT_B1C), "b1c_prompt": PROMPT_B1C,
              "compression_points": ["单行无缩进 JSON(禁止 pretty-print)", "inventory 上限 12", "flags 只列真项(liq/heat/comb) 缺省即未知",
                                     "label 用短枚举、缺省即未知", "class_checks 数组→7 类 dict 映射(值三态,可 :oX 绑对象)",
                                     "attrs{value,basis} 嵌套→flags 串 + 每对象单一 ≤40字 ev", "禁止结论字段/围栏/markdown",
                                     "保留 inv 空→cls 必须 unable_to_check(不得 checked_not_found/normal)"],
              "scope_caveat": ("B1c raw 单发口径(同 task-38 A/B1),不发 max_tokens=用服务端默认 1024 上限,正是被测目标。"
                               "4 张合成图 pilot = 可行性/方向证据,非准确率、非 A/B 验收;未跑 dev/blind_v1;未改 config/src;未提交 git;"
                               "未做解析失败后二次重试。参考标签取 synth_manifest 文生图自标(informational)。"),
              "http": {"budget": HTTP_BUDGET, "logical_calls": len({r["tag"] for r in HTTP_LOG}),
                       "http_attempts": len(HTTP_LOG), "rounds": len(all_rounds),
                       "by_status": {str(s): sum(1 for r in HTTP_LOG if r["status"] == s) for s in {r["status"] for r in HTTP_LOG}},
                       "response_format_downgrades": sum(1 for r in HTTP_LOG if r.get("downgraded_response_format"))},
              "baseline_B1_from_task38": baseline, "rounds": all_rounds, "final_round_summary": last,
              "key_hygiene": "API Key 仅存于进程环境/config,未打印、未落盘;请求体 base64 图片未写入任何产物;raw 响应只存模型文本。",
              "raw_dump": "reports/fusion/prompt_ab_compact_pilot_work/raw_responses.json + http_log.json"}
    (WORK / "raw_responses.json").write_text(json.dumps(dumps, ensure_ascii=False, indent=2), encoding="utf-8")
    (WORK / "http_log.json").write_text(json.dumps(
        [{k: x for k, x in r.items() if k != "content"} for r in HTTP_LOG], ensure_ascii=False, indent=2), encoding="utf-8")
    (WORK / f"run{'_'.join(str(i+1) for i in range(len(all_rounds)))}_prompt_ab_compact_pilot.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"http": report["http"], "baseline_B1": baseline, "final_round_summary": last},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
