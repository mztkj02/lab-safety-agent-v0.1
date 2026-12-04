"""在 CPU 上训练一个轻量视觉先验模型，并把结果导出为「谁都能读」的知识库。

必须先把话说清楚（这也是答辩要讲的）：这不是训练一个深度视觉大模型。
本机没有 GPU 训练环境（无 torch / ultralytics，下载受限），84 张标注图也远不够
从零训练检测网络。这里训练的是**特征 + 多项逻辑回归**的轻量分类器：

- 特征：32×32 灰度图 + 颜色直方图 + 4×4 边缘密度，共约 1.1k 维，纯 numpy/PIL；
- 模型：带类别权重的 softmax 回归（L2），全批量梯度下降，几十毫秒收敛；
- 用法：不是替代多模态模型，而是作为**先验/检索工具**——给 Agent 一个
  「这张图更像哪类风险、历史上有哪些相似标注样本」的参考，并可回退兜底。

真正的价值在导出物：训练结果连同标注索引、规则、试剂登记表一起写进
`knowledge/lab_kb.sqlite` + `knowledge/lab_kb.json`。以后换更强的 Agent，
直接读这个库即可，不需要重新训练——特征规格、类别、权重、阈值、指标都在里面。

用法：
    python scripts/train_vision_kb.py            # 训练 + 评估 + 写 knowledge/
    python scripts/train_vision_kb.py --dry-run  # 只训练评估，不写文件
"""

import argparse
import csv
import hashlib
import json
import time
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FEATURE_SPEC = {
    "version": "v1",
    "gray": [32, 32],
    "color_hist_bins": 16,
    "edge_grid": [4, 4],
    "normalize": "mean_std",
    "dtype": "float32",
}
CLASSES = ["normal", "ppe_missing", "reagent_management", "flammable_near_heat",
           "food_or_drink", "spill_or_obstruction"]


def load_external_normals(root: Path) -> tuple[list[Path], list[Path]]:
    """读外部图初筛结果，返回 (训练用正常图, 留出正常图)。

    外部图来自 Wikimedia Commons（见 scripts/fetch_public_lab_images.py）：
    关键词/分类只给弱标签，这里只取「人工初筛为普通实验室场景」的那一批当负样本，
    按文件名哈希 7:3 切分，留出集不参与训练，用来量「正常实验室照片会不会被误判成风险」。
    """
    import csv
    import hashlib

    label_csv = root / "data" / "external_labels.csv"
    manifest = root / "data" / "external" / "manifest.jsonl"
    if not label_csv.exists() or not manifest.exists():
        return [], []
    triage = {}
    with label_csv.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            triage[row["file"]] = row
    normals = []
    for line in manifest.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        import json

        item = json.loads(line)
        row = triage.get(item["file"])
        if row and row["label"] == "normal":
            path = root / "data" / "external" / item["file"]
            if path.exists():
                normals.append(path)
    train, holdout = [], []
    for path in normals:
        bucket = int(hashlib.sha256(path.name.encode()).hexdigest(), 16) % 10
        (train if bucket < 7 else holdout).append(path)
    return train, holdout


def _load_labels(csv_path: Path) -> List[Dict[str, str]]:
    with csv_path.open(encoding="utf-8-sig", newline="") as fh:
        return [row for row in csv.DictReader(fh)]


def _resolve_image(row: Dict[str, str]) -> Path:
    """标注里的 file_path 优先；否则按 id 去 data/synth、data/web_raw 找。"""
    raw = (row.get("file_path") or "").strip()
    if raw:
        path = PROJECT_ROOT / raw
        if path.exists():
            return path
    sid = row["sample_id"].strip()
    for candidate in (PROJECT_ROOT / "data" / "synth" / f"{sid}.jpg",
                      PROJECT_ROOT / "data" / "web_raw" / f"{sid.removeprefix('web_')}.jpg",
                      PROJECT_ROOT / "data" / "web_raw" / f"{sid}.jpg"):
        if candidate.exists():
            return candidate
    return PROJECT_ROOT / raw if raw else PROJECT_ROOT / "data" / "synth" / f"{sid}.jpg"


def features(image_path: Path) -> np.ndarray:
    with Image.open(image_path) as img:
        rgb = img.convert("RGB").resize((64, 64))
        arr = np.asarray(rgb, dtype=np.float32) / 255.0
    gray = arr.mean(axis=2)
    small = np.asarray(Image.fromarray((gray * 255).astype(np.uint8)).resize((32, 32)), dtype=np.float32) / 255.0
    gray_vec = small.reshape(-1)
    hist = []
    for ch in range(3):
        h, _ = np.histogram(arr[:, :, ch], bins=FEATURE_SPEC["color_hist_bins"], range=(0.0, 1.0))
        hist.append(h.astype(np.float32) / arr[:, :, ch].size)
    # 边缘密度：Sobel 绝对值后按 4×4 网格求均值
    gx = np.abs(np.diff(gray, axis=1))
    gy = np.abs(np.diff(gray, axis=0))
    edge = np.zeros((4, 4), dtype=np.float32)
    for i in range(4):
        for j in range(4):
            patch = gx[i * 16:(i + 1) * 16, j * 16:(j + 1) * 16]
            edge[i, j] = float(patch.mean()) if patch.size else 0.0
    return np.concatenate([gray_vec, np.concatenate(hist), edge.reshape(-1)]).astype(np.float32)


class SoftmaxRegression:
    """纯 numpy 多项逻辑回归。参数小、可解释、导出后任何语言都能读。"""

    def __init__(self, n_features: int, n_classes: int, l2: float = 1e-2):
        self.W = np.zeros((n_features, n_classes), dtype=np.float32)
        self.b = np.zeros(n_classes, dtype=np.float32)
        self.l2 = l2

    def fit(self, X, y, epochs: int = 400, lr: float = 0.5, class_weight: Dict[int, float] | None = None):
        n = X.shape[0]
        weights = np.ones(n, dtype=np.float32)
        if class_weight:
            for idx, label in enumerate(y):
                weights[idx] = class_weight.get(int(label), 1.0)
        weights /= weights.mean()
        Y = np.zeros((n, self.W.shape[1]), dtype=np.float32)
        Y[np.arange(n), y] = 1.0
        for _ in range(epochs):
            logits = X @ self.W + self.b
            logits -= logits.max(axis=1, keepdims=True)
            probs = np.exp(logits)
            probs /= probs.sum(axis=1, keepdims=True)
            diff = (probs - Y) * weights[:, None]
            grad_W = X.T @ diff / n + self.l2 * self.W
            grad_b = diff.sum(axis=0) / n
            self.W -= lr * grad_W
            self.b -= lr * grad_b
        return self

    def predict_proba(self, X):
        logits = X @ self.W + self.b
        logits -= logits.max(axis=1, keepdims=True)
        probs = np.exp(logits)
        return probs / probs.sum(axis=1, keepdims=True)


def _macro_f1(y_true, y_pred, n_classes: int) -> float:
    f1s = []
    for c in range(n_classes):
        tp = int(((y_pred == c) & (y_true == c)).sum())
        fp = int(((y_pred == c) & (y_true != c)).sum())
        fn = int(((y_pred != c) & (y_true == c)).sum())
        if tp + fp + fn == 0:
            continue
        p = tp / (tp + fp) if tp + fp else 0.0
        r = tp / (tp + fn) if tp + fn else 0.0
        f1s.append(0.0 if p + r == 0 else 2 * p * r / (p + r))
    return float(np.mean(f1s)) if f1s else 0.0


def main() -> None:
    parser = argparse.ArgumentParser(description="训练轻量视觉先验并导出知识库")
    parser.add_argument("--dry-run", action="store_true", help="只训练评估，不写 knowledge/")
    args = parser.parse_args()

    dev_rows = _load_labels(PROJECT_ROOT / "data" / "web_labels_dev.csv")
    test_rows = _load_labels(PROJECT_ROOT / "data" / "web_labels_test.csv")

    def build(rows):
        X, y, ids = [], [], []
        for row in rows:
            rt = row["risk_type"].strip()
            if rt not in CLASSES:
                continue
            path = _resolve_image(row)
            if not path.exists():
                continue
            X.append(features(path))
            y.append(CLASSES.index(rt))
            ids.append(row["sample_id"].strip())
        return np.stack(X), np.array(y, dtype=np.int64), ids

    X_train, y_train, train_ids = build(dev_rows)
    X_test, y_test, test_ids = build(test_rows)

    ext_train, ext_holdout = load_external_normals(PROJECT_ROOT)
    if ext_train:
        ext_feats = []
        for path in ext_train:
            try:
                ext_feats.append(features(path))
            except Exception:  # noqa: BLE001
                continue
        if ext_feats:
            X_train = np.vstack([X_train, np.stack(ext_feats)])
            y_train = np.concatenate([y_train, np.zeros(len(ext_feats), dtype=np.int64)])
            train_ids = train_ids + [p.stem for p in ext_train][:len(ext_feats)]
            print(f"并入外部正常图 {len(ext_feats)} 张（留出 {len(ext_holdout)} 张不参与训练）")
    print(f"训练集（dev）：{len(train_ids)} 张｜测试集：{len(test_ids)} 张｜特征 {X_train.shape[1]} 维")

    mean = X_train.mean(axis=0)
    std = X_train.std(axis=0) + 1e-6
    Xt = (X_train - mean) / std
    Xs = (X_test - mean) / std

    counts = np.bincount(y_train, minlength=len(CLASSES)).astype(np.float32)
    class_weight = {i: float(len(y_train) / (len(CLASSES) * max(c, 1))) for i, c in enumerate(counts)}
    model = SoftmaxRegression(Xt.shape[1], len(CLASSES)).fit(Xt, y_train, class_weight=class_weight)

    train_acc = float((model.predict_proba(Xt).argmax(axis=1) == y_train).mean())
    probs = model.predict_proba(Xs)
    pred = probs.argmax(axis=1)
    test_acc = float((pred == y_test).mean())
    test_f1 = _macro_f1(y_test, pred, len(CLASSES))

    # 诚实基线：测试集里最多的类全猜它，能到多少？先验打不过它就等于没用。
    majority = int(np.bincount(y_train, minlength=len(CLASSES)).argmax())
    majority_acc = float((y_test == majority).mean())
    # kNN 参考（k=5）：不训练，只投票，用来说明「模型是不是比瞎猜强」
    def knn_pred(k: int = 5):
        out = []
        for i in range(len(Xs)):
            dist = np.linalg.norm(Xt - Xs[i], axis=1)
            idx = np.argsort(dist)[:k]
            out.append(int(np.bincount(y_train[idx], minlength=len(CLASSES)).argmax()))
        return np.array(out)
    knn = knn_pred(5)
    knn_acc = float((knn == y_test).mean())
    knn_f1 = _macro_f1(y_test, knn, len(CLASSES))
    confusion = {}
    for t, p in zip(y_test, pred):
        confusion.setdefault(CLASSES[int(t)], {})
        confusion[CLASSES[int(t)]][CLASSES[int(p)]] = confusion[CLASSES[int(t)]].get(CLASSES[int(p)], 0) + 1

    print(f"训练集准确率：{train_acc:.3f}｜测试集准确率：{test_acc:.3f}｜测试集 macro F1：{test_f1:.3f}")
    print(f"参照：多数类（{CLASSES[majority]}）准确率 {majority_acc:.3f}｜kNN(5) 准确率 {knn_acc:.3f} / F1 {knn_f1:.3f}")
    if test_acc <= majority_acc:
        print("结论：这个先验打不过「全猜最多类」，只能当检索/辅助信号，不能单独用来判定。")
    print("测试集混淆（行=真值，列=预测）：")
    for cls in CLASSES:
        row = confusion.get(cls)
        if row:
            print("  ", cls, row)

    holdout_fpr = None
    if ext_holdout:
        holdout_probs = []
        for path in ext_holdout:
            try:
                vec = (features(path) - mean) / std
            except Exception:  # noqa: BLE001
                continue
            prob = model.predict_proba(vec[None, :])[0]
            holdout_probs.append(1.0 - float(prob[0]))  # 非 normal 的概率
        if holdout_probs:
            holdout_fpr = float(sum(1 for p in holdout_probs if p > 0.5) / len(holdout_probs))
            print(f"外部留出正常图误报率（先验口径）：{holdout_fpr:.3f}"
                  f"（{len(holdout_probs)} 张，被先验判成非 normal 的比例）")

    payload = {
        "trained_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "feature_spec": FEATURE_SPEC,
        "classes": CLASSES,
        "mean": mean.tolist(),
        "std": std.tolist(),
        "weights": model.W.tolist(),
        "bias": model.b.tolist(),
        "train_samples": len(train_ids),
        "test_samples": len(test_ids),
        "train_accuracy": round(train_acc, 4),
        "test_accuracy": round(test_acc, 4),
        "test_macro_f1": round(test_f1, 4),
        "majority_class": CLASSES[majority],
        "majority_baseline_accuracy": round(majority_acc, 4),
        "knn5_accuracy": round(knn_acc, 4),
        "knn5_macro_f1": round(knn_f1, 4),
        "usable_as_standalone_detector": bool(test_acc > majority_acc and test_f1 > 0.3),
        "external_normal_train": len(ext_train),
        "external_normal_holdout": len(ext_holdout),
        "external_holdout_false_positive_rate": (round(holdout_fpr, 4)
                                                 if holdout_fpr is not None else None),
        "confusion": confusion,
        "honest_note": (
            "特征 + 多项逻辑回归的轻量分类器，不是深度视觉模型；84 张标注图只能支撑这种规模。"
            "用途是先验与检索，不替代多模态模型；测试集数字只来自这一次固定划分。"
        ),
    }
    out_dir = PROJECT_ROOT / "knowledge"
    out_dir.mkdir(parents=True, exist_ok=True)
    if not args.dry_run:
        (out_dir / "vision_model.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        # 逐样本预测也留档：以后换模型可以对比「先验是不是变好了」
        rows = []
        for sid, true_idx, prob_row in zip(test_ids, y_test, probs):
            rows.append({
                "sample_id": sid,
                "true": CLASSES[int(true_idx)],
                "pred": CLASSES[int(prob_row.argmax())],
                "probs": {c: round(float(p), 4) for c, p in zip(CLASSES, prob_row)},
            })
        (out_dir / "vision_predictions_test.json").write_text(
            json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"已写入 {out_dir / 'vision_model.json'} 与 vision_predictions_test.json")


if __name__ == "__main__":
    main()
