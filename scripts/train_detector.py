"""在 CPU 上微调检测器（YOLO26n/s）。

用法：
  python scripts/train_detector.py --model yolo26n.pt --epochs 30 --imgsz 416
  python scripts/train_detector.py --epochs 1          # 测速

数据：data/detect（prelabel_dataset.py 生成）
产物：models/lab_detector/weights/best.pt
"""

import argparse
import time
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
DATA = PROJECT / "data" / "detect" / "dataset_split.yaml"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="yolo26n.pt")
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--imgsz", type=int, default=416)
    parser.add_argument("--batch", type=int, default=8)
    parser.add_argument("--device", default="cpu")
    args = parser.parse_args()

    from ultralytics import YOLO

    weights = Path(r"D:\XHHinfo\relate-sandbox\weights\yolo26m.pt")
    base = args.model
    project = PROJECT / "models" / "lab_detector"
    project.mkdir(parents=True, exist_ok=True)

    model = YOLO(base)
    start = time.time()
    results = model.train(
        data=str(DATA),
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        device=args.device,
        project=str(project),
        name="run",
        exist_ok=True,
        workers=8,
        patience=10,
        verbose=True,
    )
    elapsed = time.time() - start
    print(f"训练结束，用时 {elapsed/60:.1f} 分钟")
    print("best:", getattr(results, "save_dir", project / "run"))
    _ = weights  # 备用的本地权重路径，避免 ultralytics 联网


if __name__ == "__main__":
    main()
