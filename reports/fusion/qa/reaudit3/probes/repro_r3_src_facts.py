"""R3 src-facts probes (read-only; run with .venv/Scripts/python.exe from project root)."""
import json
import sys
import traceback

sys.path.insert(0, "src")


def show(name, fn):
    print("=" * 20, name)
    try:
        out = fn()
        print(json.dumps(out, ensure_ascii=False, default=str)[:2000])
    except Exception as exc:  # noqa: BLE001
        print("EXC", type(exc).__name__, repr(exc))
        traceback.print_exc(limit=4)


def probe_guard_offlist_flag_keyerror():
    from facts_v2_guard import guard_facts_response
    raw = {
        "inv": [{"id": "o1", "region": "center", "category": "container",
                 "flags": "liq,bogus", "evidence": "容器内有液体", "conf": 0.9}],
        "cls": {"reagent_management": "candidate_objects:o1"},
    }
    r = guard_facts_response(json.dumps(raw, ensure_ascii=False), risk_types=["reagent_management"])
    return {"status": r["status"], "violations": dict(r["violations"])}


def probe_guard_duplicate_cls_last_wins():
    from facts_v2_guard import guard_facts_response
    raw = {
        "inv": [{"id": "o1", "region": "center", "category": "container",
                 "label": "absent", "evidence": "标签缺失", "conf": 0.9}],
        "cls": [
            {"risk_type": "reagent_management", "state": "candidate_objects", "object_ids": ["o1"]},
            {"risk_type": "reagent_management", "state": "checked_not_found"},
        ],
    }
    r = guard_facts_response(json.dumps(raw, ensure_ascii=False), risk_types=["reagent_management"])
    return {"status": r["status"], "needs_human_review": r["needs_human_review"],
            "violations": dict(r["violations"]), "class_checks": r["class_checks"],
            "risk_candidates": r["risk_candidates"]}


def probe_guard_huge_int_confidence_overflow():
    from facts_v2_guard import guard_facts_response
    raw = {
        "inv": [{"id": "o1", "region": "center", "category": "container",
                 "label": "absent", "evidence": "标签缺失", "conf": 10 ** 400}],
        "cls": {"reagent_management": "candidate_objects:o1"},
    }
    r = guard_facts_response(json.dumps(raw, ensure_ascii=False), risk_types=["reagent_management"])
    return {"status": r["status"], "violations": dict(r["violations"])}


def probe_guard_huge_int_bbox_overflow():
    from facts_v2_guard import guard_facts_response
    raw = {
        "inv": [{"id": "o1", "region": "center", "category": "container",
                 "label": "absent", "evidence": "标签缺失", "conf": 0.9,
                 "bb": [0, 0, 10 ** 400, 1]}],
        "cls": {"reagent_management": "candidate_objects:o1"},
    }
    r = guard_facts_response(json.dumps(raw, ensure_ascii=False), risk_types=["reagent_management"])
    return {"status": r["status"], "violations": dict(r["violations"])}


def probe_gateway_known_rt_without_class_check():
    from fact_candidate_gateway import gate_fact_candidates
    g = {"status": "ok", "risk_candidates": ["reagent_management"], "inventory": [],
         "class_checks": {}, "violations": {}, "needs_human_review": False}
    out = gate_fact_candidates(g, cfg={"enabled": True, "a5_enabled": False, "a8_enabled": False})
    c = out["candidates"][0] if out["candidates"] else {}
    return {"decision": out["decision"], "cand_decision": c.get("decision"),
            "reasons": c.get("reasons"), "tier": c.get("tier_hint")}


def probe_adapter_ignores_needs_human_review():
    from facts_v2_guard import guard_facts_response
    from facts_v2_rule_adapter import build_facts_patch
    raw = {
        "inv": [{"id": "o1", "region": "center", "category": "container",
                 "label": "absent", "evidence": "容器标签缺失", "conf": 0.85}],
        "cls": {"reagent_management": "candidate_objects:o1,ghost"},
    }
    g = guard_facts_response(json.dumps(raw, ensure_ascii=False), risk_types=["reagent_management"])
    a = build_facts_patch(g, "reagent_management")
    return {"guard_status": g["status"], "needs_human_review": g["needs_human_review"],
            "violations": dict(g["violations"]), "adapter_outcome": a["outcome"],
            "patch_keys": sorted(a["patch"])}


def probe_active_evidence_usage_zero():
    from active_evidence import run_active_evidence
    finding = {"status": "uncertain", "severity": "high", "confidence": 0.5,
               "risk_type": "reagent_management", "rule_id": "RR-REAGENT-LABEL-001",
               "bbox": [0, 0, 10, 10]}
    calls = []

    def llm(req):
        calls.append(1)
        if len(calls) == 1:
            return {"bogus": 1, "usage": {"total_tokens": 0}}
        return {"facts": {"label_status": "missing"}, "usage": {"total_tokens": 0}}

    out = run_active_evidence([finding], image=(100, 100), llm=llm,
                              cfg={"enabled": True, "max_requests": 1, "max_calls": 3,
                                   "max_tokens": 100000, "timeout_s": 2,
                                   "max_retries_per_request": 1})
    r = out["results"][0] if out["results"] else {}
    return {"calls": len(calls), "budget": out["budget"], "status": r.get("status"),
            "attempts": r.get("attempts"), "tokens": r.get("tokens")}


def probe_gateway_stub_huge_confidence():
    from fact_candidate_gateway import gate_fact_candidates
    g = {"status": "ok", "risk_candidates": ["reagent_management"],
         "inventory": [{"id": "o1", "category": "container", "label": "absent",
                        "evidence": "标签缺失", "confidence": 10 ** 400}],
         "class_checks": {"reagent_management": {"state": "candidate_objects",
                                                  "valid_object_ids": ["o1"]}},
         "violations": {}, "needs_human_review": False}
    out = gate_fact_candidates(g, cfg={"enabled": True, "a5_enabled": False, "a8_enabled": False})
    return {"decision": out["decision"], "candidates": out["candidates"]}


def probe_guard_bad_flag_shape_silent():
    from facts_v2_guard import guard_facts_response
    raw = {
        "inv": [{"id": "o1", "region": "center", "category": "container",
                 "label": "absent", "flags": {"liq": True},
                 "evidence": "容器标签缺失", "conf": 0.9}],
        "cls": {"reagent_management": "candidate_objects:o1"},
    }
    r = guard_facts_response(json.dumps(raw, ensure_ascii=False), risk_types=["reagent_management"])
    return {"status": r["status"], "needs_human_review": r["needs_human_review"],
            "violations": dict(r["violations"])}


def probe_guard_label_offlist_silent():
    from facts_v2_guard import guard_facts_response
    raw = {
        "inv": [{"id": "o1", "region": "center", "category": "container",
                 "label": "unreadable", "evidence": "容器标签看不清", "conf": 0.9}],
        "cls": {"reagent_management": "candidate_objects:o1"},
    }
    r = guard_facts_response(json.dumps(raw, ensure_ascii=False), risk_types=["reagent_management"])
    return {"status": r["status"], "needs_human_review": r["needs_human_review"],
            "violations": dict(r["violations"]),
            "label": r["inventory"][0]["label"]}


def probe_adapter_upgrade_despite_guard_human():
    from facts_v2_guard import guard_facts_response
    from facts_v2_rule_adapter import run_rule_reentry_shadow
    raw = {
        "inv": [{"id": "o1", "region": "center", "category": "food_drink",
                 "evidence": "实验台面上有一袋面包", "conf": 0.9}],
        "cls": {"food_or_drink": "candidate_objects:o1,ghost"},
    }
    g = guard_facts_response(json.dumps(raw, ensure_ascii=False), risk_types=["food_or_drink"])
    base_finding = {"risk_type": "food_or_drink", "rule_id": "RR-FOOD-LAB-001",
                    "status": "uncertain", "severity": "uncertain", "confidence": 0.5,
                    "evidence": "原始不确定"}
    out = run_rule_reentry_shadow(base_finding, {"scene_zone": "实验区"}, g,
                                  allow_rule_upgrade=True)
    return {"guard_needs_human_review": g["needs_human_review"],
            "guard_violations": dict(g["violations"]), "outcome": out["outcome"],
            "applied": out["applied"], "rule": out["rule"],
            "guard": out["guard"]}


def probe_gateway_stub_huge_confidence_human():
    from fact_candidate_gateway import gate_fact_candidates
    g = {"status": "ok", "risk_candidates": ["reagent_management"],
         "inventory": [{"id": "o1", "category": "container", "label": "absent",
                        "evidence": "标签缺失", "confidence": 10 ** 400}],
         "class_checks": {"reagent_management": {"state": "candidate_objects",
                                                  "valid_object_ids": ["o1"]}},
         "violations": {"x": 1}, "needs_human_review": True}
    out = gate_fact_candidates(g, cfg={"enabled": True, "a5_enabled": False, "a8_enabled": False})
    return {"decision": out["decision"], "triage": out["triage"]}


if __name__ == "__main__":
    show("guard_offlist_flag_keyerror", probe_guard_offlist_flag_keyerror)
    show("guard_duplicate_cls_last_wins", probe_guard_duplicate_cls_last_wins)
    show("guard_huge_int_confidence_overflow", probe_guard_huge_int_confidence_overflow)
    show("guard_huge_int_bbox_overflow", probe_guard_huge_int_bbox_overflow)
    show("gateway_known_rt_without_class_check", probe_gateway_known_rt_without_class_check)
    show("adapter_ignores_needs_human_review", probe_adapter_ignores_needs_human_review)
    show("active_evidence_usage_zero", probe_active_evidence_usage_zero)
    show("gateway_stub_huge_confidence", probe_gateway_stub_huge_confidence)
    show("guard_bad_flag_shape_silent", probe_guard_bad_flag_shape_silent)
    show("guard_label_offlist_silent", probe_guard_label_offlist_silent)
    show("adapter_upgrade_despite_guard_human", probe_adapter_upgrade_despite_guard_human)
    show("gateway_stub_huge_confidence_human", probe_gateway_stub_huge_confidence_human)
