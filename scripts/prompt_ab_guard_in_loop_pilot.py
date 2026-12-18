"""task-49：B1g guard-in-the-loop 一次证据自纠 pilot。

不重跑基线：读取 task-48 B1f 已存 8 帧真实 raw（reports/fusion/prompt_ab_compact_bb_evidence_f_pilot_work/raw_responses.json）
+ 原 4 张合成图。用**当前增强 facts_v2_guard**（会清空 unsupported 属性）对每帧算 pre；只对
evidence_property_mismatch>0 的帧，针对具体对象发**一次**最小反馈提示（列 unsupported 属性 + 缺哪类可见依据，
要求「要么补真正看到的可见依据、要么把该属性留空、不得编造；其余对象/cls 三态/:oX 绑定/bb 保持不变」），
同 glm-4v-flash/temp0/base64/json_object、默认 1024 上限、不发 max_tokens、≤8 HTTP。再用同一增强 guard 回放
自纠后 JSON，比较原 B1f：mismatch / weak 候选 / needs_human / clean 帧 / 候选 / 正常对照误报 / 解析截断 /
completion 峰值 / 延迟。失败/截断/无改善如实记录，不伪造。仅只读调用 guard，不改 src/config，不跑 dev/blind，不提交 git。
"""

import base64, json, mimetypes, re, subprocess, sys, time, urllib.error, urllib.request
from datetime import datetime, timezone
from pathlib import Path

PROJECT = Path(r"D:\XHHinfo\projects\lab-safety-agent-v0.1")
sys.path.insert(0, str(PROJECT / "src"))
from llm import extract_json, load_llm_settings, public_llm_settings  # noqa: E402
from facts_v2_guard import guard_facts_response, CUES  # noqa: E402  只读调用增强 guard

WORK = PROJECT / "reports" / "fusion" / "prompt_ab_guard_in_loop_pilot_work"
OUT_JSON = PROJECT / "reports" / "fusion" / "prompt_ab_guard_in_loop_pilot.json"
B1F_RAW = PROJECT / "reports" / "fusion" / "prompt_ab_compact_bb_evidence_f_pilot_work" / "raw_responses.json"
B1F_JSON = PROJECT / "reports" / "fusion" / "prompt_ab_compact_bb_evidence_f_pilot.json"
HTTP_BUDGET, TIMEOUT_S = 8, 90
RISK_TYPES = list(json.loads((PROJECT / "configs" / "strategy_current.json").read_text(encoding="utf-8"))["risk_types"])
# 各属性缺依据时对应的「可见依据」类别（措辞与 guard 的 CUES 对齐，反馈里据类别提示模型）
PROP_HINT = {
    "label:readable": "标签可读依据（能读到的字样）", "label:illegible": "标签模糊/看不清/空白/无字 等字迹依据",
    "label:absent": "标签缺失/脱落/无标签 依据", "label:back_or_occluded": "标签朝外/背向/被遮挡 朝向依据",
    "flag:liq": "液体可见依据（液面/弯月面/水滴/洒漏/反光）", "flag:heat": "火焰或发热依据（明火/燃烧/发红/面板ON/通电）",
    "flag:comb": "可燃材质依据（纸/织物/塑料/木/包装）",
}
SETTINGS = load_llm_settings()
HTTP_LOG = []
CONCLUSION_RE = re.compile(r'"(severity|risk_level|confirmed|is_risk|status|risk_type)"')


def guard_replay(raw, finish_reason="stop"):
    try:
        g = guard_facts_response(raw, finish_reason=finish_reason, risk_types=RISK_TYPES)
    except Exception as err:  # noqa: BLE001
        return {"status": f"guard_error:{type(err).__name__}", "accepted": False, "needs_human_review": True,
                "risk_candidates": [], "violations": {}, "inventory": []}
    vio = {k: int(v) for k, v in (g.get("violations") or {}).items() if int(v) > 0}
    return {"status": g.get("status"), "accepted": bool(g.get("accepted")), "needs_human_review": bool(g.get("needs_human_review")),
            "reason": g.get("reason"), "risk_candidates": g.get("risk_candidates") or [],
            "violations": vio, "inventory": g.get("inventory") or []}


def build_feedback(pre_guard_inv):
    """从 pre-guard 的逐对象 unsupported_properties 生成最小反馈行。"""
    lines = []
    for o in pre_guard_inv:
        uns = o.get("unsupported_properties") or []
        if not uns:
            continue
        ev = str(o.get("evidence") or "")
        for prop in uns:
            lines.append(f"- {o.get('id')}({o.get('category')}): 声称 {prop}，但 ev『{ev}』未含{PROP_HINT.get(prop, '对应可见依据')}"
                         f" → 要么在 ev 里补上你真正看到的该类依据，要么删掉 {prop} 留空")
    return lines


def feedback_prompt(lines, prior_json):
    return ("下面是你上一轮对这张实验室图的 facts 输出(单行JSON)。自动验收发现以下对象声明的属性缺少对应的『可见依据』:\n"
            + "\n".join(lines)
            + "\n请只针对这些被点名对象修正:每个被点名的属性(label 或某个 flag),要么在其 ev 字段补上你真正看到的可见依据"
              "(label 必须提到标签/字迹/空白/无字/朝外等;liq 提到液体/液面;heat 提到火焰/发热/发红/通电;comb 提到纸/织物/塑料/木等材质),"
              "要么直接删除该属性留空。绝不编造图中看不到的内容,不要为凑词而写。其它对象、cls 逐类三态、candidate 的 :oX 绑定、bb 一律保持不变。"
              "\n仍只输出紧凑单行 JSON(无换行无缩进无 markdown 围栏,顶层只有 inv 与 cls)。"
              "\n上一轮输出:" + prior_json)


def one_http(tag, prompt, image_path):
    if len(HTTP_LOG) >= HTTP_BUDGET:
        return {"attempts": 0, "ok": False, "error": "skipped_http_budget"}
    mime = mimetypes.guess_type(image_path.name)[0] or "image/jpeg"
    b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
    url = b64 if SETTINGS["image_format"] == "base64" else f"data:{mime};base64,{b64}"
    payload = {"model": SETTINGS["model"], "temperature": 0, "response_format": {"type": "json_object"},
               "messages": [{"role": "user", "content": [{"type": "text", "text": prompt},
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
            for enc in ("utf-8", "gb18030"):
                try:
                    rec["error"] = f"HTTP {err.code}: {body.decode(enc)[:300]}"; break
                except (UnicodeDecodeError, LookupError):
                    continue
            else:
                rec["error"] = f"HTTP {err.code}: {body.decode('utf-8','ignore')[:300]}"
            if err.code == 400 and drop_fmt:
                continue
            break
        except Exception as err:  # noqa: BLE001
            rec["status"] = "transport_error"
            rec["error"] = f"{type(err).__name__}: {err}"[:300]
            break
    rec["elapsed_ms"] = int((time.time() - t0) * 1000)
    return rec


def ref_of(sample_id, ref_map):
    return ref_map.get(sample_id, {}).get("risk_type") or "unknown"


def summarize(frames):
    """frames: list of {ref, guard(pre或post)} → 同 guard 口径聚合。"""
    def vc(k):
        return sum((f["guard"]["violations"] or {}).get(k, 0) for f in frames)
    clean = sum(1 for f in frames if f["guard"]["status"] == "ok" and not f["guard"]["needs_human_review"])
    needs = sum(1 for f in frames if f["guard"]["needs_human_review"])
    hit = sum(1 for f in frames if f["ref"] != "normal" and f["ref"] in f["guard"]["risk_candidates"])
    pos = sum(1 for f in frames if f["ref"] != "normal")
    fp = sum(1 for f in frames if f["ref"] == "normal" and f["guard"]["risk_candidates"])
    norm = sum(1 for f in frames if f["ref"] == "normal")
    return {"frames": len(frames), "evidence_property_mismatch": vc("evidence_property_mismatch"),
            "evidence_missing": vc("evidence_missing"), "candidate_weak_evidence": vc("candidate_weak_evidence"),
            "dangling_object_ids": vc("dangling_object_ids"), "invalid_bbox": vc("invalid_bbox"),
            "region_offlist": vc("region_offlist"), "category_offlist": vc("category_offlist"),
            "confidence_offanchor": vc("confidence_offanchor"), "conclusion_field_leak": vc("conclusion_field_leak"),
            "missing_class_check": vc("missing_class_check"), "state_offlist": vc("state_offlist"),
            "accepted_clean_frames": clean, "needs_human_frames": needs,
            "truncated": sum(1 for f in frames if f["guard"]["status"] == "truncated"),
            "parse_failed": sum(1 for f in frames if f["guard"]["status"] in ("parse_failed", "invalid_schema", "empty_response")),
            "positives": pos, "positives_hit": hit, "normal_controls": norm, "normal_flagged": fp,
            "total_candidates": sum(len(f["guard"]["risk_candidates"]) for f in frames)}


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "dry"
    if not B1F_RAW.exists():
        print(json.dumps({"error": "missing B1f raw_responses", "path": str(B1F_RAW)}, ensure_ascii=False)); return
    stored = json.loads(B1F_RAW.read_text(encoding="utf-8"))
    man = json.loads((PROJECT / "data" / "synth" / "synth_manifest.json").read_text(encoding="utf-8", errors="replace"))
    ref_map = {i["sample_id"]: i for i in man.get("items", [])}
    frames = []
    for key, v in stored.items():
        m = re.match(r"B1f_(.+)_r(\d+)", key)
        if not m:
            continue
        name, rnd = m.group(1), m.group(2)
        raw = v.get("raw", "")
        if not raw.strip():
            continue
        frames.append({"key": key, "sample_id": name, "round": int(rnd), "raw": raw, "ref": ref_of(name, ref_map),
                       "pre": guard_replay(raw)})

    if mode == "dry":
        qual = [f for f in frames if (f["pre"]["violations"] or {}).get("evidence_property_mismatch", 0) > 0]
        print(json.dumps({"mode": "dry", "arm": "B1g", "model": SETTINGS["model"], "has_api_key": bool(SETTINGS["api_key"]),
                          "sent_max_tokens": False, "http_budget": HTTP_BUDGET, "guard": "facts_v2_guard+clear_unsupported",
                          "stored_frames": len(frames), "qualifying_mismatch_frames": len(qual),
                          "per_frame_pre_mismatch": {f["key"]: (f["pre"]["violations"] or {}).get("evidence_property_mismatch", 0) for f in frames},
                          "would_correct": [f["key"] for f in qual]}, ensure_ascii=False, indent=2))
        return

    # 真实自纠：只发 mismatch>0 的帧
    dumps = {}
    for f in frames:
        pm = (f["pre"]["violations"] or {}).get("evidence_property_mismatch", 0)
        f["qualified"] = pm > 0
        f["unsupported_detail"] = [{"id": o.get("id"), "unsupported": o.get("unsupported_properties"),
                                    "claimed_label": o.get("claimed_label"), "claimed_flags": o.get("claimed_flags"),
                                    "ev": o.get("evidence")} for o in f["pre"]["inventory"] if o.get("unsupported_properties")]
        if not pm:
            f["action"] = "skipped_clean"; f["post"] = f["pre"]; continue
        path = PROJECT / "data" / "synth" / f"{f['sample_id']}.jpg"
        if not path.exists():
            f["action"] = "missing_image"; f["post"] = f["pre"]; continue
        if len(HTTP_LOG) >= HTTP_BUDGET:
            f["action"] = "http_budget_exhausted"; f["post"] = f["pre"]; continue
        lines = build_feedback(f["pre"]["inventory"])
        rec = one_http(f"B1g:{f['key']}", feedback_prompt(lines, f["raw"]), path)
        f["http"] = {"attempts": rec.get("attempts"), "status": rec.get("status"), "error": rec.get("error"),
                     "elapsed_ms": rec.get("elapsed_ms"), "usage": rec.get("usage") or {}, "finish_reason": rec.get("finish_reason"),
                     "raw_chars": len(rec.get("content") or ""), "ok": bool(rec.get("ok"))}
        corr_raw = rec.get("content") or ""
        try:
            json.loads(corr_raw); f["strict_json"] = True
        except Exception:  # noqa: BLE001
            f["strict_json"] = False
        f["parse_ok"] = bool(corr_raw.strip()) and f["pre"]["status"] != "parse_failed"
        f["post"] = guard_replay(corr_raw, rec.get("finish_reason") or "stop")
        f["action"] = "corrected" if rec.get("ok") else "http_failed"
        dumps[f["key"]] = {"prior_raw": f["raw"], "corrected_raw": corr_raw, "pre": f["pre"], "post": f["post"]}

    pre_frames = [{"ref": f["ref"], "guard": f["pre"]} for f in frames]
    post_frames = [{"ref": f["ref"], "guard": f["post"]} for f in frames]
    pre_agg, post_agg = summarize(pre_frames), summarize(post_frames)
    corrects = [f for f in frames if f.get("http")]
    ct_vals = [ (f["http"]["usage"] or {}).get("completion_tokens") for f in corrects if f.get("http")]
    ms_vals = [ f["http"]["elapsed_ms"] for f in corrects ]

    try:
        head = subprocess.run(["git", "-C", str(PROJECT), "rev-parse", "--short", "HEAD"],
                              capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception:  # noqa: BLE001
        head = "unknown"
    report = {"task": "task-49 B1g guard-in-the-loop one-shot self-correct pilot",
              "generated_at": datetime.now(timezone.utc).isoformat(), "branch_head": {"branch": "1218noon", "head": head},
              "backend_masked": public_llm_settings(SETTINGS), "temperature": 0, "timeout_s": TIMEOUT_S,
              "sent_max_tokens": False, "guard_version": "src/facts_v2_guard.guard_facts_response (enhanced: counts evidence_property_mismatch AND clears unsupported label/flag, records claimed_*/unsupported_properties)",
              "method": "不重跑基线；读 task-48 B1f 8 帧真实 raw + 原4图；pre=current guard 判 mismatch>0 的帧，各发 1 次最小反馈(逐对象 unsupported+缺依据类别，补依据或留空，保持其它/cls/绑定/bb)；post=同 guard 回放自纠输出；对比 pre vs post 全 8 帧。",
              "scope_caveat": "4 图 pilot=方向证据,非准确率/验收;未跑 dev/blind;未改 config/src(guard 仅只读);未提交 git;每帧只自纠一次。guard 会清空 unsupported 属性,但 mismatch 违规仍计,故 mismatch 不降即措辞/属实未修。",
              "http": {"budget": HTTP_BUDGET, "logical_calls": len({r["tag"] for r in HTTP_LOG}),
                       "http_attempts": len(HTTP_LOG), "by_status": {str(s): sum(1 for r in HTTP_LOG if r["status"] == s) for s in {r["status"] for r in HTTP_LOG}},
                       "response_format_downgrades": sum(1 for r in HTTP_LOG if r.get("downgraded_response_format"))},
              "frames_total": len(frames), "corrected_frames": len(corrects),
              "selfcorrect_completion_tokens_max": max([v for v in ct_vals if v], default=None),
              "selfcorrect_elapsed_ms_max": max(ms_vals, default=None), "selfcorrect_elapsed_ms_median": sorted(ms_vals)[len(ms_vals) // 2] if ms_vals else None,
              "aggregate_PRE_B1f_same_guard": pre_agg, "aggregate_POST_selfcorrect": post_agg,
              "delta_post_minus_pre": {k: (post_agg.get(k) - pre_agg.get(k)) for k in
                                       ("evidence_property_mismatch", "candidate_weak_evidence", "needs_human_frames",
                                        "accepted_clean_frames", "normal_flagged", "truncated", "parse_failed") if isinstance(post_agg.get(k), int) and isinstance(pre_agg.get(k), int)},
              "per_frame": [{"key": f["key"], "sample_id": f["sample_id"], "round": f["round"], "ref": f["ref"],
                             "action": f.get("action"), "pre_mismatch": (f["pre"]["violations"] or {}).get("evidence_property_mismatch", 0),
                             "post_mismatch": (f["post"]["violations"] or {}).get("evidence_property_mismatch", 0),
                             "pre_weak": (f["pre"]["violations"] or {}).get("candidate_weak_evidence", 0),
                             "post_weak": (f["post"]["violations"] or {}).get("candidate_weak_evidence", 0),
                             "pre_needs_human": f["pre"]["needs_human_review"], "post_needs_human": f["post"]["needs_human_review"],
                             "pre_status": f["pre"]["status"], "post_status": f["post"]["status"],
                             "post_finish": (f.get("http") or {}).get("finish_reason"), "post_completion": ((f.get("http") or {}).get("usage") or {}).get("completion_tokens"),
                             "pre_candidates": f["pre"]["risk_candidates"], "post_candidates": f["post"]["risk_candidates"],
                             "unsupported_detail": f.get("unsupported_detail"), "http": f.get("http")} for f in frames],
              "key_hygiene": "API Key 仅存于进程环境/config,未打印、未落盘;base64 图片未写入任何产物;raw/自纠后文本仅存模型文本+guard 结论。",
              "raw_dump": "reports/fusion/prompt_ab_guard_in_loop_pilot_work/raw_responses.json + http_log.json"}
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / "raw_responses.json").write_text(json.dumps(dumps, ensure_ascii=False, indent=2), encoding="utf-8")
    (WORK / "http_log.json").write_text(json.dumps(
        [{k: x for k, x in r.items() if k != "content"} for r in HTTP_LOG], ensure_ascii=False, indent=2), encoding="utf-8")
    (WORK / "run1_prompt_ab_guard_in_loop_pilot.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    OUT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"http": report["http"], "corrected_frames": len(corrects),
                      "PRE_B1f": pre_agg, "POST": post_agg, "delta": report["delta_post_minus_pre"],
                      "selfcorrect_completion_max": report["selfcorrect_completion_tokens_max"],
                      "selfcorrect_elapsed": {"max_ms": report["selfcorrect_elapsed_ms_max"], "median_ms": report["selfcorrect_elapsed_ms_median"]},
                      "per_frame": report["per_frame"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
