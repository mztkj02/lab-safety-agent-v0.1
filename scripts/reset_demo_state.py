"""把演示产生的临时痕迹清掉（**默认不动交付证据**）。

用途：跑完占位数据集的演示后，清掉上传文件、抽帧、会话报告等临时产物。

**不要**用它来"重置项目"：`versions/`、`reports/experiments/`、`memory/cases.json`
都是交付证据（策略版本、三组对比、纠错案例），默认不碰；确实要清必须显式 `--hard`。
`memory/lab_inventory.json` 是人工标注的长期记忆，任何情况下都不会被删除。

用法：
    python scripts/reset_demo_state.py            # 预演，列出会删什么
    python scripts/reset_demo_state.py --yes      # 只清临时产物
    python scripts/reset_demo_state.py --yes --hard   # 连同版本/实验结果/案例库一起清（危险）
"""

import argparse
import shutil
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]

#: 临时产物：删了不影响任何交付物
TEMP_TARGETS = [
    "reports/sessions",
    "reports/uploads",
    "reports/frames",
    "reports/smoke",
    "reports/video_test",
    "data/demo",
    "data/demo_video",
]

#: 交付证据：只有 --hard 才会动
EVIDENCE_TARGETS = [
    "versions",
    "reports/experiments",
]

#: 清空内容（保留文件）
TEMP_FILES = {
    "reports/tool_calls.jsonl": "",
}

EVIDENCE_FILES = {
    "memory/cases.json": "[]\n",
}

#: 任何情况下都不删的文件（人工标注的长期记忆）
PROTECTED = ("memory/lab_inventory.json",)


def main() -> None:
    parser = argparse.ArgumentParser(description="清理演示临时产物（默认不动交付证据）")
    parser.add_argument("--yes", action="store_true", help="确认执行删除")
    parser.add_argument("--hard", action="store_true",
                        help="连 versions/、reports/experiments/、memory/cases.json 一起清（会丢证据）")
    args = parser.parse_args()

    targets = list(TEMP_TARGETS) + (EVIDENCE_TARGETS if args.hard else [])
    files = dict(TEMP_FILES)
    if args.hard:
        files.update(EVIDENCE_FILES)

    print("将清理以下内容：")
    for target in targets:
        path = PROJECT_ROOT / target
        print(f"  - {target}（{'存在' if path.exists() else '不存在'}）")
    for target in files:
        print(f"  - 清空 {target}")
    if not args.hard:
        print("\n保留（交付证据，不删）：versions/、reports/experiments/、memory/cases.json")
        print("确实要清这些，请加 --hard —— 会丢掉策略版本、三组对比与纠错案例。")
    print(f"永远保留：{'、'.join(PROTECTED)}")

    if not args.yes:
        print("\n这是预演模式，未做任何改动。确认后请加 --yes 重新执行。")
        return

    for target in targets:
        if target in PROTECTED:
            continue
        path = PROJECT_ROOT / target
        if path.exists():
            shutil.rmtree(path)
            print(f"已删除 {target}")

    for target, content in files.items():
        if target in PROTECTED:
            continue
        path = PROJECT_ROOT / target
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        print(f"已重置 {target}")

    print("\n清理完成。交付证据与试剂登记表均未改动。")


if __name__ == "__main__":
    main()
