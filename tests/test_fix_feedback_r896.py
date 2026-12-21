"""r896 fixes: feedback provenance / opt-in boundary / rollback validation order + feedback-origin rollback.

Each test below is written to fail on the pre-fix tree (2026-12-21):
- FB-01: auto_case was rendered as "你的复核反馈".
- FB-02: accuracy_optin alone enabled feedback tuning / external LLM consent.
- FB-03: rollback restored the rules snapshot before the gate rejected the target.
- S3-01: a previously active, feedback-origin superseded version was withdrawn as a draft instead of rolled back.
"""

import json
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import feedback_tuning_r891 as ft  # noqa: E402
import self_evolution as se  # noqa: E402


# ---------------------------------------------------------------------------
# FB-01: exemplar provenance
# ---------------------------------------------------------------------------


def test_fb01_exemplar_block_marks_auto_cases_as_non_human_and_keeps_provenance():
    auto = {
        "sample_id": "auto1", "predicted_types": ["reagent_management"], "action": "confirm",
        "corrected_types": ["reagent_management"], "reviewer": "auto_dev_loop",
        "at": "2026-12-20T10:00:00", "source": "memory/cases.json",
        "origin": "auto_case", "human_reviewed": False,
    }
    human = {
        "sample_id": "human1", "predicted_types": ["reagent_management"], "action": "reject",
        "corrected_types": [], "reviewer": "alice",
        "at": "2026-12-20T11:00:00", "source": "events.sqlite3",
        "origin": "human_review", "human_reviewed": True,
    }
    ex = ft.build_exemplars([auto, human], max_n=2)
    by_id = {i["sample_id"]: i for i in ex["positive"] + ex["negative"]}
    assert by_id["auto1"]["origin"] == "auto_case" and by_id["auto1"]["human_reviewed"] is False
    assert by_id["human1"]["origin"] == "human_review" and by_id["human1"]["human_reviewed"] is True

    block = ft.inject_exemplars("规则", ex)
    assert "来自你的复核反馈" not in block
    assert "你的复核" not in ft.EXEMPLAR_HEADING
    assert "自动回路" in block and "非人审" in block
    assert "人工复核" in block
    # The auto item is explicitly not described as human review.
    auto_line = next(line for line in block.splitlines() if "sample_id=auto1" in line)
    assert "自动回路" in auto_line and "非人审" in auto_line
    human_line = next(line for line in block.splitlines() if "sample_id=human1" in line)
    assert "人工复核" in human_line


# ---------------------------------------------------------------------------
# FB-02: accuracy_optin is not feedback-tuning / external-LLM consent
# ---------------------------------------------------------------------------


def test_fb02_accuracy_optin_is_not_feedback_tuning_consent(tmp_path):
    assert ft.is_optin({"accuracy_optin": True}) is False
    info = ft.optin_info({"accuracy_optin": True})
    assert info["effective"] is False
    assert info["accuracy_optin"] is True  # still reported as a local-accuracy setting
    assert info["rule"] != "feedback_tuning_optin"
    # The dedicated switch is still the only thing that enables the module.
    assert ft.is_optin({"feedback_tuning_optin": True}) is True

    root = tmp_path / "proj"
    (root / "configs").mkdir(parents=True)
    (root / "memory").mkdir()
    (root / "configs" / "ux_preferences.json").write_text(
        json.dumps({"accuracy_optin": True}), encoding="utf-8"
    )
    (root / "memory" / "cases.json").write_text("[]", encoding="utf-8")
    calls = []

    def fake_llm(system, user):
        calls.append((system, user))
        return "{}"

    res = ft.run_tuning(root, prefs_path="configs/ux_preferences.json", prompt_text="规则", llm_call=fake_llm)
    assert res["enabled"] is False and res["status"] == "not_enabled"
    assert res["proposals"] == [] and res["threshold_suggestions"] == []
    assert calls == [], "accuracy_optin must not send feedback to an external model"
    assert res["optin"]["rule"] != "feedback_tuning_optin"


# ---------------------------------------------------------------------------
# FB-03 / S3-01: rollback validation order and historical feedback-origin versions
# ---------------------------------------------------------------------------


def _write_project(tmp_path: Path, *, current: str, versions: dict, snapshots: dict,
                   rules: list | None = None, cases: list | None = None) -> Path:
    root = tmp_path / "proj"
    (root / "configs").mkdir(parents=True)
    (root / "versions").mkdir()
    (root / "rules").mkdir()
    (root / "memory").mkdir()
    (root / "rules" / "lab_safety_rules.json").write_text(
        json.dumps(rules or [{"rule_id": "R-CURRENT"}], ensure_ascii=False), encoding="utf-8"
    )
    for version, data in versions.items():
        (root / "versions" / f"strategy_{version}.json").write_text(
            json.dumps(data, ensure_ascii=False), encoding="utf-8"
        )
    for version, snap in snapshots.items():
        (root / "versions" / f"rules_{version}.json").write_text(
            json.dumps(snap, ensure_ascii=False), encoding="utf-8"
        )
    (root / "configs" / "strategy_current.json").write_text(
        json.dumps(versions[current], ensure_ascii=False), encoding="utf-8"
    )
    (root / "memory" / "cases.json").write_text(
        json.dumps(cases or [], ensure_ascii=False), encoding="utf-8"
    )
    return root


def _v(version, *, accepted=True, status="active", **extra):
    entry = {"from": "prev", "to": version, "status": status}
    if accepted is not None:
        entry["dev_metrics"] = {"accepted": accepted}
    entry.update(extra)
    return {"version": version, "risk_types": [], "change_log": [entry]}


def test_fb03_failed_rollback_does_not_restore_rules_snapshot(tmp_path):
    versions = {
        "v0.1": _v("v0.1"),
        # target has no dev gate result and is not the baseline whitelist -> must be refused
        "v0.2": _v("v0.2", accepted=None, status="pending_human_confirmation"),
    }
    root = _write_project(
        tmp_path, current="v0.1", versions=versions,
        snapshots={"v0.2": [{"rule_id": "R-OLD-TARGET"}]},
        rules=[{"rule_id": "R-CURRENT"}],
    )
    before = (root / "rules" / "lab_safety_rules.json").read_text(encoding="utf-8")

    with pytest.raises(ValueError, match="开发集闸门"):
        se.rollback_strategy(root, "v0.2", approved_by="李四")

    assert (root / "rules" / "lab_safety_rules.json").read_text(encoding="utf-8") == before, \
        "failed rollback must not leave the target rules snapshot installed"
    current = json.loads((root / "configs" / "strategy_current.json").read_text(encoding="utf-8"))
    assert current["version"] == "v0.1"


def test_s301_previously_active_feedback_superseded_version_rolls_back(tmp_path):
    target = _v(
        "v0.2", accepted=True, status="superseded",
        origin="manual_feedback_r841", feedback_id="fb1", review_id="rev1",
        approved_by="张三",
    )
    versions = {"v0.1": _v("v0.1"), "v0.2": target, "v0.3": _v("v0.3")}
    cases = [{"case_id": "case_fb1", "feedback_id": "fb1", "review_id": "rev1",
              "withdrawn": False, "original_risk_type": "ppe_missing"}]
    root = _write_project(
        tmp_path, current="v0.3", versions=versions,
        snapshots={
            "v0.1": [{"rule_id": "R-CURRENT"}],
            "v0.2": [{"rule_id": "R-AT-V2"}],
            "v0.3": [{"rule_id": "R-CURRENT"}],
        },
        rules=[{"rule_id": "R-CURRENT"}],
        cases=cases,
    )

    se.rollback_strategy(root, "v0.2", approved_by="李四")

    current = json.loads((root / "configs" / "strategy_current.json").read_text(encoding="utf-8"))
    assert current["version"] == "v0.2", "a previously active feedback-origin version must be restored, not withdrawn"
    entry = [e for e in current["change_log"] if e.get("to") == "v0.2"][-1]
    assert entry["status"] == "active" and not current.get("withdrawn")
    assert json.loads((root / "versions" / "strategy_v0.2.json").read_text(encoding="utf-8"))["change_log"][-1]["status"] == "active"
    assert json.loads((root / "rules" / "lab_safety_rules.json").read_text(encoding="utf-8")) == [{"rule_id": "R-AT-V2"}]
    keep = json.loads((root / "memory" / "cases.json").read_text(encoding="utf-8"))
    assert keep[0].get("withdrawn") is False, "rolling back to a historical version must not withdraw its case"


def test_s301_never_active_feedback_draft_is_still_withdrawn(tmp_path):
    draft = _v("v0.3", accepted=None, status="pending_human_confirmation",
               origin="review_auto_feedback_r841", review_id="rev1", feedback_id="fb1")
    versions = {"v0.1": _v("v0.1"), "v0.2": _v("v0.2"), "v0.3": draft}
    cases = [{"case_id": "case_fb1", "feedback_id": "fb1", "review_id": "rev1", "withdrawn": False}]
    root = _write_project(
        tmp_path, current="v0.2", versions=versions,
        snapshots={"v0.1": [{"rule_id": "R-CURRENT"}], "v0.2": [{"rule_id": "R-CURRENT"}]},
        rules=[{"rule_id": "R-CURRENT"}], cases=cases,
    )
    before = (root / "rules" / "lab_safety_rules.json").read_text(encoding="utf-8")

    se.rollback_strategy(root, "v0.3", approved_by="李四")

    assert json.loads((root / "configs" / "strategy_current.json").read_text(encoding="utf-8"))["version"] == "v0.2"
    draft_data = json.loads((root / "versions" / "strategy_v0.3.json").read_text(encoding="utf-8"))
    assert draft_data["change_log"][-1]["status"] == "withdrawn" and draft_data.get("withdrawn") is True
    assert json.loads((root / "memory" / "cases.json").read_text(encoding="utf-8"))[0].get("withdrawn") is True
    assert (root / "rules" / "lab_safety_rules.json").read_text(encoding="utf-8") == before
