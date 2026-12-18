"""用已训练的风险预测模型刷新已有报告里的 risk_forecast 字段（离线、确定性）。

用途：规则/提示词迭代后不想重跑昂贵的 VLM API，只更新报告中的风险预测块。
不修改 findings / metrics，因此评测数字保持不变。

用法：
    python scripts/iter_refresh_forecast.py --reports reports/iter_v13_1218/multi
    python scripts/iter_refresh_forecast.py --reports reports/iter_v13_1218/multi --model models/risk_forecast.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from risk_forecast import RiskForecaster  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports", required=True, help="报告目录（含 *_report.json）")
    parser.add_argument("--model", default=str(ROOT / "models" / "risk_forecast.json"))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    reports_dir = Path(args.reports)
    model_path = Path(args.model)
    if not reports_dir.is_dir():
        print(f"报告目录不存在：{reports_dir}")
        return 1
    forecaster = RiskForecaster.load(model_path)
    updated = 0
    for path in sorted(reports_dir.glob("*_report.json")):
        report = json.loads(path.read_text(encoding="utf-8"))
        forecast = forecaster.forecast(report)
        if args.dry_run:
            print(path.name, forecast["predicted_risks"], forecast["overall_level"])
            continue
        report["risk_forecast"] = forecast
        path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        updated += 1
    if not args.dry_run:
        print(f"updated {updated} reports in {reports_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
