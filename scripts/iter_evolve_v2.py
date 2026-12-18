"""自进化 v2 入口：困难样本挖掘 + 配对统计闸门。

用法（在项目根目录）：
  .venv\\Scripts\\python.exe scripts\\iter_evolve_v2.py mine  --reports reports\\iter_v8_1218\\multi --labels data\\web_labels_test.csv --out reports\\iter_evolution_v2\\hard_cases_v8
  .venv\\Scripts\\python.exe scripts\\iter_evolve_v2.py evolve --a reports\\iter_baseline_1218\\multi --b reports\\iter_v8_1218\\multi --labels data\\web_labels_test.csv --name-a baseline --name-b v8 --out reports\\iter_evolution_v2

说明：本脚本只是 `src/evolution_v2.py` 的薄封装，便于在迭代流程中复现。
- `mine`：对一次运行做困难样本挖掘（FP/FN/弃权/分析失败 + 根因分类 + 关联规则证据）。
- `evolve`：比较基线运行与新运行，跑 McNemar 精确检验 + 配对 bootstrap（Macro F1），
  输出统计闸门结论与 REPORT.md；只有“Macro F1 提升且统计显著”才通过闸门，
  不通过则拒绝晋升（避免小样本噪声把策略带偏）。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from evolution_v2 import main  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(main())
