"""中文 OCR 封装（RapidOCR / PP-OCRv4 ONNX，离线，无需 paddle）。

Mirage 自带的 OCR 只认拉丁字母，中文一个字都读不出来。这里用 RapidOCR 补上：
中英混排都能读，模型走 ONNX Runtime，和 YOLO / Mirage 共用同一个 venv。
"""
import numpy as np


class CnOcr:
    """Lazy-loaded RapidOCR wrapper. Failure to load disables OCR, never crashes the pipeline.

    Tuned config (measured on this machine, 3-run medians, 900x620 text-heavy image):
      defaults            -> 5.40 s
      t8 + max_side 1280  -> 2.31 s   (kept; cls stays on for rotated-text robustness)
      + cls off           -> 2.22 s   (only 0.1 s faster, not worth losing rotation)
    """

    def __init__(self, min_score=0.50, threads=8, max_side_len=1280):
        self.min_score = min_score
        self.engine = None
        self.load_error = None
        self._cfg = {
            "Global.intra_op_num_threads": max(1, int(threads)),
            "Global.max_side_len": int(max_side_len),
            "Global.text_score": float(min_score),
        }
        self._load()

    def _load(self):
        try:
            from rapidocr_onnxruntime import RapidOCR
            self.engine = RapidOCR(**self._cfg)
        except Exception as e:                      # noqa: BLE001
            self.load_error = f"{type(e).__name__}: {e}"

    @property
    def available(self):
        return self.engine is not None

    def read(self, rgb, min_score=None):
        """rgb: HxWx3 uint8. Returns list of {text, score, box:[x1,y1,x2,y2]}.

        Never raises: an OCR failure yields an empty list plus an `error` entry.
        """
        if not self.available:
            return []
        thr = self.min_score if min_score is None else min_score
        try:
            # RapidOCR accepts ndarray in BGR order; our array is RGB
            bgr = np.ascontiguousarray(rgb[:, :, ::-1])
            result, _elapse = self.engine(bgr)
        except Exception as e:                      # noqa: BLE001
            return [{"error": f"{type(e).__name__}: {e}"}]

        blocks = []
        for item in (result or []):
            try:
                box, text, score = item[0], str(item[1]).strip(), float(item[2])
            except (IndexError, TypeError, ValueError):
                continue
            if not text or score < thr:
                continue
            xs = [p[0] for p in box]
            ys = [p[1] for p in box]
            blocks.append({
                "text": text,
                "score": round(score, 4),
                "box": [int(min(xs)), int(min(ys)), int(max(xs)), int(max(ys))],
                "source": "rapidocr",
            })
        # reading order: cluster by line (y centre), then left to right
        blocks.sort(key=lambda b: (round((b["box"][1] + b["box"][3]) / 2 / 12), b["box"][0]))
        return blocks


def has_cjk(s):
    """True if the string contains any CJK ideograph."""
    return any("\u4e00" <= ch <= "\u9fff" for ch in s)
