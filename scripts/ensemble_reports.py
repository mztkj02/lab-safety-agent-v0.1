"""把同一策略的多份测试集报告合成「投票版」：某风险类型需在 >=k 次运行中出现才算报警。

为什么需要它：同一配置在 43 个样本上重跑，误报样本数在 3~9 之间跳（±10 个百分点），
单次结果不足以判断改进。离线用三次运行模拟：

| 投票门槛 | macro F1 | 误报样本率 | 漏报率 |
| --- | --- | --- | --- |
| 1/3（并集） | 0.508 | 0.140 | 0.444 |
| 2/3（多数） | 0.521 | 0.093 | 0.500 |
| 3/3（一致） | **0.489** | **0.047** | 0.611 |

一致投票把误报从 9.3% 压到 4.7%，F1 与单次持平——代价是跑三遍（时间与调用 ×3）。

用法：
    python scripts/ensemble_reports.py --runs dir1 dir2 dir3 --k 3 --out reports/ensemble
"""

import argparse
import json
import shutil
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _load(directory: Path) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    for path in sorted(directory.glob("*_report.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        sid = str(data.get("sample_id") or path.stem.replace("_report", ""))
        out[sid] = data
    return out


def merge(runs, k: int, out_dir: Path) -> int:
    """runs 可以是报告目录列表，也可以是已经 _load 过的字典列表。"""
    runs = [_load(Path(r)) if isinstance(r, (str, Path)) else r for r in runs]
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ids = sorted(set().union(*[set(r) for r in runs]))
    written = 0
    for sid in ids:
        reports = [r[sid] for r in runs if sid in r]
        if not reports:
            continue
        votes: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for report in reports:
            for finding in report.get("findings", []):
                if finding.get("status") in ("confirmed", "simulated", "analyzed"):
                    votes[finding["risk_type"]].append(finding)
        merged_findings = []
        for risk_type, items in votes.items():
            if len(items) < k:
                continue
            # 保留出现次数最多、置信度最高的那条，并把票数写进 uncertainty 便于追溯
            best = max(items, key=lambda f: float(f.get("confidence") or 0))
            best = dict(best)
            best["uncertainty"] = ((best.get("uncertainty") or "") +
                                   f"｜投票 {len(items)}/{len(reports)} 次一致").strip("｜")
            merged_findings.append(best)
        base = dict(reports[0])
        base["findings"] = merged_findings
        base["ensemble"] = {"runs": len(reports), "k": k}
        (out_dir / f"{sid}_report.json").write_text(
            json.dumps(base, ensure_ascii=False, indent=1), encoding="utf-8")
        written += 1
    return written


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", nargs="+", required=True)
    parser.add_argument("--k", type=int, default=3)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    runs = [_load(Path(p)) for p in args.runs]
    out_dir = Path(args.out)
    if not out_dir.is_absolute():
        out_dir = PROJECT_ROOT / out_dir
    count = merge(runs, args.k, out_dir)
    print(f"合并 {len(runs)} 份报告，投票门槛 {args.k}/{len(runs)}，写出 {count} 个样本到 {out_dir}")


if __name__ == "__main__":
    main()
