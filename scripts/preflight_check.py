"""开演前自检：把「答辩前必做」的检查串成一条命令。

用法：
    .venv/Scripts/python.exe scripts/preflight_check.py          # 含测试
    .venv/Scripts/python.exe scripts/preflight_check.py --fast   # 跳过测试

设计原则：只检查能机器验证的事实（文件在不在、数字对不对得上、接口能不能起），
不做主观判断。有一项失败就以非 0 退出，方便现场「跑一遍再上台」。
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC = PROJECT_ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

OK = "✓"
FAIL = "✗"
WARN = "!"

failures: list[str] = []
warnings: list[str] = []


def check(label: str, condition: bool, detail: str = "", warn_only: bool = False) -> None:
    if condition:
        print(f"  {OK} {label}{('：' + detail) if detail else ''}")
        return
    mark = WARN if warn_only else FAIL
    print(f"  {mark} {label}{('：' + detail) if detail else ''}")
    (warnings if warn_only else failures).append(label)


def section(title: str) -> None:
    print(f"\n[{title}]")


def read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def count_csv(path: Path, column: str = "risk_type") -> dict:
    import csv
    from collections import Counter

    counter = Counter()
    with path.open(encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            for part in (row.get(column) or "normal").replace(";", "|").split("|"):
                part = part.strip() or "normal"
                counter[part] += 1
    return counter


def main() -> int:
    parser = argparse.ArgumentParser(description="答辩/演示前自检")
    parser.add_argument("--fast", action="store_true", help="跳过 pytest")
    args = parser.parse_args()

    print("实验室危险场景识别与自进化 Agent — 开演前自检")
    print(f"项目目录：{PROJECT_ROOT}")

    section("1. 运行环境")
    check("Python 可用", sys.version_info >= (3, 10), sys.version.split()[0])
    try:
        import flask  # noqa: F401

        check("Flask 已安装（Web 界面需要）", True)
    except ImportError:
        check("Flask 已安装（Web 界面需要）", False, "pip install flask")

    from llm import describe_backend

    backend = describe_backend()
    if backend["mode"] == "api":
        check("模型后端", True, f"真实 API（{backend['model']}）")
    else:
        check("模型后端", False, "当前是模拟模式：只能演示流程，不能声称识别结论", warn_only=True)

    section("2. 数据与标注")
    summary = read_json(PROJECT_ROOT / "data" / "dataset_summary.json") or {}
    dev_csv = PROJECT_ROOT / "data" / "web_labels_dev.csv"
    test_csv = PROJECT_ROOT / "data" / "web_labels_test.csv"
    check("开发集标注存在", dev_csv.exists(), dev_csv.name)
    check("测试集标注存在", test_csv.exists(), test_csv.name)
    if dev_csv.exists() and test_csv.exists():
        dev = count_csv(dev_csv)
        test = count_csv(test_csv)
        merged = dev + test
        declared = (summary.get("by_type") or {})
        same_types = all(merged.get(t, 0) == n for t, n in declared.items()) if declared else False
        check("dataset_summary 与两份 CSV 逐类一致", same_types,
              f"total={sum(merged.values())}，declared={sum(declared.values())}" if declared else "summary 缺 by_type")
        check("划分数量 dev=41 / test=43", sum(dev.values()) == 41 and sum(test.values()) == 43,
              f"dev={sum(dev.values())} / test={sum(test.values())}", warn_only=True)

    section("3. 策略与规则库")
    current = read_json(PROJECT_ROOT / "configs" / "strategy_current.json") or {}
    check("当前策略版本", bool(current.get("version")), str(current.get("version")))
    rules_raw = read_json(PROJECT_ROOT / "rules" / "lab_safety_rules.json")
    rules = rules_raw.get("rules", []) if isinstance(rules_raw, dict) else (rules_raw or [])
    check("规则库可读", bool(rules), f"{len(rules)} 条")
    versions = sorted(p.name for p in (PROJECT_ROOT / "versions").glob("strategy_v*.json"))
    check("版本快照存在", len(versions) >= 2, f"{len(versions)} 个")

    from self_evolution import analyze_cases

    cases = analyze_cases(PROJECT_ROOT)
    check("案例库可读", cases.get("total_cases") is not None,
          f"共 {cases.get('total_cases')} 条，其中有实质信息 {cases.get('informative_cases')} 条，"
          f"空转 {cases.get('empty_spin_cases')} 条")

    section("3b. 试剂登记表与相容性规则")
    try:
        from lab_memory import LabInventory
        from reagent_rules import check_incompatibility, load_rules

        inventory = LabInventory(PROJECT_ROOT / "memory" / "lab_inventory.json")
        items = inventory.items()
        check("登记表可读", bool(items) or True,
              f"{len(items)} 条（空表也能跑，只是没有试剂命中与相容性提醒）", warn_only=True)
        compat_rules = load_rules()
        check("相容性规则可读",
              bool(compat_rules.get("class_pairs")) and bool(compat_rules.get("named_pairs")),
              f"类别对 {len(compat_rules.get('class_pairs', []))} 条 / "
              f"具体物质对 {len(compat_rules.get('named_pairs', []))} 条")
        # 变量名不能叫 warnings：脚本底部的汇总也用它，会把这里的 dict 打进「注意事项」。
        compat_warnings = check_incompatibility(items, compat_rules)
        high = sum(1 for w in compat_warnings if w.get("severity") == "high")
        check("当前登记表相容性", True,
              f"{len(compat_warnings)} 条提醒（高风险 {high} 条，含同柜混存 "
              f"{sum(1 for w in compat_warnings if w.get('same_storage'))} 条）", warn_only=True)
    except Exception as err:  # noqa: BLE001
        check("试剂登记表/相容性规则", False, f"读取失败：{err}")

    section("4. 实验产物")
    comparison = read_json(PROJECT_ROOT / "reports" / "experiments" / "comparison.json") or {}
    check("三组对比结果", bool(comparison), f"{len(comparison)} 组" if comparison else "缺 reports/experiments/comparison.json",
          warn_only=True)
    per_sample = list((PROJECT_ROOT / "reports" / "experiments").rglob("*_report.json"))
    check("逐样本报告已入库", bool(per_sample),
          f"{len(per_sample)} 份" if per_sample else "没有逐样本报告：数字无法复算，只能引用聚合表", warn_only=True)
    twin_out = (PROJECT_ROOT / "reports" / "twin")
    check("风险推演产物", twin_out.exists() and any(twin_out.rglob("twin.gif")),
          "reports/twin/" if twin_out.exists() else "缺 reports/twin/", warn_only=True)

    section("5. 演示素材")
    for name in ("data/synth/synth_confuse_01.jpg",
                 "data/synth/synth_flammable_near_heat_01.jpg",
                 "data/web_video/video_spill_persist.mp4"):
        path = PROJECT_ROOT / name
        check(f"素材 {name}", path.exists())

    section("6. 测试")
    if args.fast:
        print("  - 已跳过（--fast）")
    else:
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "tests", "-q"],
            cwd=PROJECT_ROOT, capture_output=True, text=True,
        )
        tail = (result.stdout or result.stderr).strip().splitlines()[-1:] or [""]
        check("pytest 全部通过", result.returncode == 0, tail[0])

    print("\n" + "-" * 56)
    if failures:
        print(f"结果：{len(failures)} 项失败 → 先修再上台")
        for item in failures:
            print(f"  · {item}")
        return 1
    if warnings:
        print(f"结果：可演示，但有 {len(warnings)} 项需要注意（不是错误）")
        for item in warnings:
            print(f"  · {item}")
        return 0
    print("结果：全部通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
