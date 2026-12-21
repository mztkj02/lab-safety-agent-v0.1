# -*- coding: utf-8 -*-
"""r839: VLM 不可用/429 -> 本地多路 bbox 融合 -> 规则 -> 人审 的 fallback 集成测试.

被测对象: reports/fusion/resident_optimizer/flow_integration/flow_fallback_r839.py
只读复用 src/model_gateway.py route()、src/bbox_fusion.py fuse_sources()、
src/mainpath_orchestrator_r788.py MainpathOrchestrator + EvidenceLedger。
不调用真实 VLM/网络；故障为注入，bbox 为缓存 pilot15 预测。
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from autonomous_risk_orchestrator import canonical_json, sha256_hex, verify_ledger

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "reports/fusion/resident_optimizer/flow_integration/flow_fallback_r839.py"
EVIDENCE_JSON = ROOT / "reports/fusion/resident_optimizer/flow_integration/flow_fallback_r839.json"
LEDGERS_JSON = ROOT / "reports/fusion/resident_optimizer/flow_integration/flow_fallback_r839_ledgers.json"

SCENARIOS = ("normal", "vlm_unavailable", "vlm_429", "fallback_failure")
DEGRADED = ("vlm_unavailable", "vlm_429", "fallback_failure")
LOCAL_SOURCES = {"owlv2", "grounding_dino", "coco_yolo_ens"}


@pytest.fixture(scope="module")
def mod():
    spec = importlib.util.spec_from_file_location("flow_fallback_r839", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def run(mod):
    # write=False: 测试不覆盖已交付的证据文件
    return mod.run_integration(write=False)


# --------------------------------------------------------------------------- #
# 1. 正常路径对照（缓存 VLM 回放，与 r834 同口径）
# --------------------------------------------------------------------------- #
def test_normal_path_replays_r834_route_counts_and_is_ledger_verified(mod, run):
    normal = run["scenarios"]["normal"]["summary"]
    assert normal["n_frames_in"] == normal["n_ledger_records"] == 10
    assert normal["silent_drop"] == 0
    assert normal["route_counts"] == {
        "human_review_required": 7,
        "no_candidate_with_abstention": 0,
        "auto_candidate": 1,
        "no_candidate": 2,
    }
    assert normal["ledger_verify_ok"] is True
    assert normal["ledger_reload_verify_ok"] is True
    assert normal["fallback_frames"] == 0

    by_id = {f["sample_id"]: f for f in run["scenarios"]["normal"]["frames"]}
    assert by_id["risk_022"]["frame_decision"] == "auto_candidate"  # 唯一 yes 帧
    assert {sid for sid, f in by_id.items() if f["frame_decision"] == "no_candidate"} == {"extheat_016", "extheat_034"}
    assert by_id["risk_022"]["vlm_attempts"] == 1

    # normal 的 no_candidate 帧也保留 suppressed 候选证据（路由计数不变、不进人审）
    ledger = run["_ledgers"]["normal"]
    for index, entry in enumerate(ledger):
        rec = entry["record"]
        assert rec["frame_decision"] == by_id[rec["frame_id"]]["frame_decision"]  # noqa: E501
        assert rec["candidates"], f"ledger#{index} missing route evidence"
        if rec["frame_decision"] == "no_candidate":
            cand = rec["candidates"][0]
            assert cand["decision"] == "suppressed"
            assert "upstream_no_candidate" in cand["reasons"]
            assert rec["human_review_queue_id"] is None
            assert cand["evidence"]["recorded_status"] == "no"


# --------------------------------------------------------------------------- #
# 2. VLM unavailable（健康 fail -> route 无 primary）-> 本地融合 -> 规则 -> 人审
# --------------------------------------------------------------------------- #
def test_vlm_unavailable_route_has_no_primary_and_falls_back_to_local_fusion(mod, run):
    preview = run["route_preview"]["vlm_unavailable"]
    assert preview["primary"] is None
    assert preview["candidate_ids"] == []
    assert preview["fallback_chain"] == ["local_bbox_fusion", "rules", "human_review"]
    assert preview["local_fusion_source_ids"] == ["coco_yolo_ens", "grounding_dino", "owlv2"]

    summary = run["scenarios"]["vlm_unavailable"]["summary"]
    assert summary["route_counts"] == {
        "human_review_required": 10,
        "no_candidate_with_abstention": 0,
        "auto_candidate": 0,
        "no_candidate": 0,
    }
    assert summary["silent_drop"] == 0
    assert summary["human_review_items"] == 10
    assert summary["ledger_verify_ok"] is True
    assert summary["ledger_reload_verify_ok"] is True
    assert summary["fallback_frames"] == 10
    assert all(n > 0 for n in summary["local_fusion_n_boxes"].values())
    assert summary["local_fusion_ms"]["n"] == 10
    assert summary["local_fusion_ms"]["median"] is not None
    assert summary["local_fusion_ms"]["min"] >= 0.0

    for frame in run["scenarios"]["vlm_unavailable"]["frames"]:
        assert frame["path"] == "fallback"
        assert frame["trigger"] == "vlm_unavailable"
        assert frame["vlm_attempts"] == 0  # route 没 primary，未发起 VLM 调用
        assert frame["frame_decision"] == "human_review_required"
        assert frame["human_review_enqueued"] is True
        assert frame["fail_closed"] is False
        fb = frame["fallback"]
        assert fb["n_sources"] == 3
        assert set(fb["sources"]) == LOCAL_SOURCES
        assert fb["rule_id"] == "FB-R1"
        assert fb["rule_decision"] == "human_review_required"
        assert fb["fusion_ms"] >= 0.0
        assert fb["fallback_ms"] >= fb["fusion_ms"]
        assert len(fb["bbox_digest"]) == 64
        assert fb["top_boxes"]


# --------------------------------------------------------------------------- #
# 3. VLM 429：重试 1 次仍 429 -> fallback；错误码/尝试次数进证据
# --------------------------------------------------------------------------- #
def test_vlm_429_retries_once_then_falls_back_without_silent_drop(mod, run):
    summary = run["scenarios"]["vlm_429"]["summary"]
    assert summary["vlm_attempts"] == [2]
    assert summary["fallback_frames"] == 10
    assert summary["route_counts"] == {
        "human_review_required": 10,
        "no_candidate_with_abstention": 0,
        "auto_candidate": 0,
        "no_candidate": 0,
    }
    assert summary["silent_drop"] == 0
    assert summary["human_review_items"] == 10
    assert summary["ledger_verify_ok"] is True
    assert summary["ledger_reload_verify_ok"] is True
    assert all(n > 0 for n in summary["local_fusion_n_boxes"].values())

    for frame in run["scenarios"]["vlm_429"]["frames"]:
        assert frame["path"] == "fallback"
        assert frame["trigger"] == "vlm_429"
        assert frame["vlm_attempts"] == 2
        assert frame["vlm_http_status"] == 429
        assert frame["vlm_error"] == "vlm_429"
        assert frame["frame_decision"] == "human_review_required"
        assert frame["human_review_enqueued"] is True
        assert frame["fail_closed"] is False

    ledger = run["_ledgers"]["vlm_429"]
    assert len(ledger) == 10
    ev = ledger[0]["record"]["candidates"][0]["evidence"]["fallback"]
    assert ev["trigger"] == "vlm_429"
    assert ev["vlm"]["http_status"] == 429
    assert len(ev["vlm"]["attempts"]) == 2
    assert [a["http_status"] for a in ev["vlm"]["attempts"]] == [429, 429]
    assert ev["local_fusion"]["n_sources"] == 3
    assert ev["local_fusion"]["n_boxes"] > 0
    assert ev["rule"]["rule_id"] == "FB-R1"
    assert "vlm_429" in ev["fallback_reason"]
    assert "human_review_required" in ev["fallback_reason"]
    # 429 之后 route 链里 VLM 仍是候选，但实际走了 local_bbox_fusion
    assert ev["route"]["primary"] == "deepseek_vlm"
    assert "local_bbox_fusion" in ev["route"]["fallback_chain"]
    assert "rules" in ev["route"]["fallback_chain"]
    assert ev["route"]["fallback_chain"][-1] == "human_review"

    # 本地融合结果确定，与完整框证据一致
    bboxes = run["_bboxes"]
    assert ev["local_fusion"]["n_boxes"] == bboxes["extheat_004"]["n_boxes"]
    assert ev["local_fusion"]["bbox_digest"] == bboxes["extheat_004"]["bbox_digest"]


# --------------------------------------------------------------------------- #
# 4. 失败可传播：429 之后本地融合也失败 -> fail-closed 人审 + error 入账 + verify ok
# --------------------------------------------------------------------------- #
def test_fallback_stage_failure_propagates_and_frame_still_lands_in_ledger(mod, run):
    summary = run["scenarios"]["fallback_failure"]["summary"]
    assert summary["fail_closed"] == 10
    assert summary["human_review_items"] == 10
    assert summary["route_counts"]["human_review_required"] == 10
    assert summary["route_counts"]["no_candidate"] == 0
    assert summary["silent_drop"] == 0
    assert summary["ledger_verify_ok"] is True
    assert summary["ledger_reload_verify_ok"] is True

    for frame, entry in zip(run["scenarios"]["fallback_failure"]["frames"], run["_ledgers"]["fallback_failure"]):
        assert frame["path"] == "fallback_failed"
        assert frame["trigger"] == "vlm_429"
        assert frame["fail_closed"] is True
        assert frame["error"].startswith("fallback_failed:local_fusion_unavailable")
        assert frame["frame_decision"] == "human_review_required"
        assert frame["human_review_enqueued"] is True
        rec = entry["record"]
        assert rec["fail_closed"] is True
        assert rec["error"] == frame["error"]
        assert rec["candidates"][0]["evidence"]["fallback"]["error"] == frame["error"]
        assert rec["candidates"][0]["evidence"]["fallback"]["local_fusion"]["error"] == "local_fusion_unavailable"
        assert "fallback_stage_failed" in rec["reasons"]


# --------------------------------------------------------------------------- #
# 5. 证据绑定 + 全帧 route/fallback 原因 + 不允许自动确认
# --------------------------------------------------------------------------- #
def test_every_ledger_record_carries_route_or_fallback_evidence(mod, run):
    for scenario in SCENARIOS:
        ledger = run["_ledgers"][scenario]
        assert len(ledger) == 10
        for entry in ledger:
            rec = entry["record"]
            assert rec["candidates"], f"{scenario} ledger#{entry['index']} has no candidate evidence"
            assert rec["confirmed"] is False
            assert rec["auto_confirm"] is False
            assert rec["auto_confirm_allowed"] is False
            assert rec["wired_into_default_pipeline"] is False
            assert rec["frame_decision"] != "auto_candidate" or scenario == "normal"
            for cand in rec["candidates"]:
                ev = cand["evidence"]
                assert ev["sample_id"] == rec["frame_id"]
                assert cand["evidence_sha256"] == sha256_hex(canonical_json(ev))
                if "fallback" in ev:
                    assert ev["fallback"]["route"]["fallback_chain"][-1] == "human_review"
                else:
                    assert ev["route"]["fallback_chain"][-1] == "human_review"
            if scenario == "normal":
                ev = rec["candidates"][0]["evidence"]
                assert ev["source_mode"] == "vlm_normal"
                assert ev["vlm"]["mode"] == "replay_cached_union_zoom_r834"
                assert ev["vlm"]["live_call"] is False
                assert ev["route"]["primary"] == "deepseek_vlm"
            else:
                fb = rec["candidates"][0]["evidence"]["fallback"]
                assert fb["trigger"] in {"vlm_unavailable", "vlm_429"}
                if scenario == "fallback_failure":
                    assert fb["error"] == rec["error"]
                    assert fb["local_fusion"]["error"] == "local_fusion_unavailable"
                    assert fb["rule"] is None
                    continue
                assert set(fb["local_fusion"]["sources"]) == LOCAL_SOURCES
                assert fb["local_fusion"]["n_boxes"] > 0
                assert len(fb["local_fusion"]["bbox_digest"]) == 64
                assert fb["local_fusion"]["top_boxes"]
                assert fb["rule"]["auto_candidate"] is False
                assert fb["fallback_reason"].startswith(fb["trigger"])


# --------------------------------------------------------------------------- #
# 6. ledger 可 verify：独立重载已交付证据 + 篡改可检测
# --------------------------------------------------------------------------- #
def test_tamper_is_detected_by_ledger_verify(mod, run):
    tc = run["tamper_check"]
    assert tc["detected"] is True
    assert tc["verify_ok"] is False
    assert tc["first_bad_index"] == tc["tampered_index"] == 3
    assert tc["errors"] and tc["errors"][0]["error"] == "record_hash_mismatch"

    # 原 ledger 仍 verify ok
    assert verify_ledger(run["_ledgers"]["vlm_429"])["ok"] is True


def test_delivered_ledger_and_evidence_files_reload_verify(mod):
    if not LEDGERS_JSON.exists() or not EVIDENCE_JSON.exists():
        pytest.skip("r839 evidence files not generated yet")
    ledgers = json.loads(LEDGERS_JSON.read_text(encoding="utf-8"))
    assert set(ledgers["ledgers"]) == set(SCENARIOS)
    for scenario, entries in ledgers["ledgers"].items():
        result = verify_ledger(entries)
        assert result["ok"] is True, (scenario, result["errors"])
        assert result["n_records"] == 10
        assert ledgers["heads"][scenario] == entries[-1]["record_hash"]
    evidence = json.loads(EVIDENCE_JSON.read_text(encoding="utf-8"))
    assert evidence["checks_ok"] is True
    assert all(c["ok"] for c in evidence["checks"])
    names = {c["name"] for c in evidence["checks"]}
    assert "ledger_tamper_detected" in names
    assert "config_and_registry_unchanged_by_run" in names
    assert "every_frame_carries_candidate_evidence_including_normal_no_candidate" in names


def test_run_did_not_modify_configs_and_reports_are_redacted(mod, run):
    check = next(c for c in run["checks"] if c["name"] == "config_and_registry_unchanged_by_run")
    assert check["ok"] is True
    # 证据里不含任何 API key 值；也不应出现 mock 之外的凭据字段
    blob = json.dumps(run["scenarios"], ensure_ascii=False)
    assert "Bearer " not in blob
    assert "apiKeyEnv" not in blob
