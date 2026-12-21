"""r889 / AUDIT_CODE_r883 P2-12：自进化写路径并发安全回归。

- 并发 record_feedback 不再丢 case（旧逻辑：读→append→整文件写，后写覆盖先写）；
- 并发 propose_strategy_version 不再抢到同一个新版本号互相覆盖草案；
- 原子写不留下 .tmp 残留，cases.json 始终是完整 JSON。
"""

from __future__ import annotations

import json
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from self_evolution import (  # noqa: E402
    propose_strategy_version,
    record_feedback,
)


def _make_root(tmp_path: Path) -> tuple[Path, Path]:
    root = tmp_path / "proj"
    for sub in ("configs", "versions", "memory", "rules"):
        (root / sub).mkdir(parents=True, exist_ok=True)
    current = {
        "version": "v0.1",
        "risk_types": ["ppe_missing"],
        "risk_type_notes": {},
        "prompts": {"perception": "初始感知提示词"},
        "change_log": [{"from": "none", "to": "v0.1", "status": "active"}],
    }
    (root / "configs" / "strategy_current.json").write_text(
        json.dumps(current, ensure_ascii=False), encoding="utf-8"
    )
    (root / "versions" / "strategy_v0.1.json").write_text(
        json.dumps(current, ensure_ascii=False), encoding="utf-8"
    )
    report = {
        "sample_id": "s1",
        "findings": [{
            "risk_type": "ppe_missing", "severity": "high",
            "status": "confirmed", "confidence": 0.8,
        }],
    }
    report_path = tmp_path / "s1_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")
    return root, report_path


def test_concurrent_record_feedback_loses_no_cases(tmp_path):
    root, report_path = _make_root(tmp_path)
    n = 24
    barrier = threading.Barrier(n)

    def write_case(i: int) -> None:
        barrier.wait(timeout=10)
        record_feedback(
            root, report_path, "ppe_missing", "ppe_missing", None,
            f"并发案例 {i}", reviewer="tester",
            feedback_id=f"fb-{i}", case_id=f"case-{i}",
        )

    with ThreadPoolExecutor(max_workers=n) as pool:
        list(pool.map(write_case, range(n)))

    memory = root / "memory"
    cases = json.loads((memory / "cases.json").read_text(encoding="utf-8"))
    assert len(cases) == n, f"并发了 {n} 条，只留下 {len(cases)} 条"
    assert {c["case_id"] for c in cases} == {f"case-{i}" for i in range(n)}
    assert [p for p in memory.iterdir() if ".tmp" in p.name] == [], "原子写不能残留 tmp"


def test_concurrent_propose_allocates_unique_versions(tmp_path):
    root, report_path = _make_root(tmp_path)
    # 先放几条案例，让提案有内容可分析
    for i in range(3):
        record_feedback(
            root, report_path, "ppe_missing", "normal", None,
            f"误报 {i}", reviewer="tester", feedback_id=f"seed-{i}",
        )
    n = 10
    barrier = threading.Barrier(n)
    current = root / "configs" / "strategy_current.json"

    def propose(i: int) -> Path:
        barrier.wait(timeout=10)
        return propose_strategy_version(
            root, current, f"并发提案 {i}", review_id=f"rv-{i}",
        )

    with ThreadPoolExecutor(max_workers=n) as pool:
        outputs = list(pool.map(propose, range(n)))

    names = [p.name for p in outputs]
    assert len(set(names)) == n, f"并发提案撞版本号：{names}"
    assert all(p.exists() for p in outputs)
    versions = root / "versions"
    assert [p for p in versions.iterdir() if ".tmp" in p.name] == []
    for p in outputs:
        data = json.loads(p.read_text(encoding="utf-8"))
        assert data["version"] == p.name[len("strategy_"):-len(".json")]

    # 下一个版本号必须接在并发分配的最大号之后，而不是回到 v0.2
    from self_evolution import next_version

    assert next_version(root) == f"v0.{n + 2}"
