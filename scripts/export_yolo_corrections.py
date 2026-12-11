"""导出已批准的人工纠错为 YOLO 增量数据集。

用法：
    python scripts/export_yolo_corrections.py
    python scripts/export_yolo_corrections.py --records memory/yolo_corrections.json \
        --out data/yolo_corrections --classes person,goggles,beaker,flask

只有 status=approved 且 reviewer 非空的记录会导出。输出目录必须为空。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from continuous_learning import DEFAULT_PATH, export_yolo_dataset  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="导出已批准纠错为 YOLO 增量数据集")
    parser.add_argument("--records", type=Path, default=DEFAULT_PATH, help="纠错记录 JSON")
    parser.add_argument("--out", type=Path, default=PROJECT_ROOT / "data" / "yolo_corrections",
                        help="输出目录（必须为空）")
    parser.add_argument("--classes", default="", help="逗号分隔的完整类别表；必须与基础数据集顺序一致")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    classes = [name.strip() for name in args.classes.split(",") if name.strip()] or None
    try:
        result = export_yolo_dataset(args.records, args.out, class_names=classes)
    except (ValueError, FileNotFoundError, FileExistsError, RuntimeError) as exc:
        print(f"导出失败：{exc}", file=sys.stderr)
        return 2
    print(f"已导出 {result['annotations']} 条标注 / {result['images']} 张图片")
    print(f"数据集：{result['data_yaml']}")
    print("注意：这是增量训练片段；正式训练需与基础数据集合并，并使用独立 test 闸门。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
