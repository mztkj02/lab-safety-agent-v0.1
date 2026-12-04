"""投票合并的单元测试：不调用模型，只用构造的报告验证门槛与字段。"""

import json
from pathlib import Path

from ensemble_reports import merge


def _write(directory: Path, sid: str, risk_types, status="confirmed"):
    directory.mkdir(parents=True, exist_ok=True)
    payload = {
        "sample_id": sid,
        "findings": [
            {"risk_type": rt, "status": status, "severity": "medium", "confidence": 0.8,
             "evidence": "构造证据", "location": "台面"}
            for rt in risk_types
        ],
    }
    (directory / f"{sid}_report.json").write_text(json.dumps(payload, ensure_ascii=False),
                                                  encoding="utf-8")


def test_merge_keeps_only_majority(tmp_path: Path):
    runs = [tmp_path / f"r{i}" for i in range(3)]
    _write(runs[0], "s1", ["reagent_management"])
    _write(runs[1], "s1", ["reagent_management"])
    _write(runs[2], "s1", [])            # 第 3 次没报
    _write(runs[0], "s2", ["ppe_missing"])   # 只出现 1 次
    _write(runs[1], "s2", [])
    _write(runs[2], "s2", [])
    out = tmp_path / "merged"
    merge(runs, 2, out)

    s1 = json.loads((out / "s1_report.json").read_text(encoding="utf-8"))
    assert [f["risk_type"] for f in s1["findings"]] == ["reagent_management"]
    assert s1["ensemble"] == {"runs": 3, "k": 2}
    assert "投票 2/3" in s1["findings"][0]["uncertainty"]

    s2 = json.loads((out / "s2_report.json").read_text(encoding="utf-8"))
    assert s2["findings"] == []


def test_merge_unanimous_drops_single_vote(tmp_path: Path):
    runs = [tmp_path / f"r{i}" for i in range(3)]
    _write(runs[0], "s1", ["spill_or_obstruction", "food_or_drink"])
    _write(runs[1], "s1", ["spill_or_obstruction"])
    _write(runs[2], "s1", ["spill_or_obstruction"])
    out = tmp_path / "merged3"
    merge(runs, 3, out)
    s1 = json.loads((out / "s1_report.json").read_text(encoding="utf-8"))
    assert [f["risk_type"] for f in s1["findings"]] == ["spill_or_obstruction"]
