"""YOLOv8 ONNX detector (COCO 80 classes), pure onnxruntime - no torch, no cv2.

Preprocessing note: the letterbox uses PIL resampling (LANCZOS when upscaling,
BILINEAR when downscaling). Nearest-neighbour upscaling was measured to break
small images badly (160x120 -> 0 detections vs 5 with proper resampling).
"""
import numpy as np
import onnxruntime as ort
from PIL import Image

COCO_NAMES = [
    "person", "bicycle", "car", "motorcycle", "airplane", "bus", "train", "truck", "boat",
    "traffic light", "fire hydrant", "stop sign", "parking meter", "bench", "bird", "cat",
    "dog", "horse", "sheep", "cow", "elephant", "bear", "zebra", "giraffe", "backpack",
    "umbrella", "handbag", "tie", "suitcase", "frisbee", "skis", "snowboard", "sports ball",
    "kite", "baseball bat", "baseball glove", "skateboard", "surfboard", "tennis racket",
    "bottle", "wine glass", "cup", "fork", "knife", "spoon", "bowl", "banana", "apple",
    "sandwich", "orange", "broccoli", "carrot", "hot dog", "pizza", "donut", "cake", "chair",
    "couch", "potted plant", "bed", "dining table", "toilet", "tv", "laptop", "mouse",
    "remote", "keyboard", "cell phone", "microwave", "oven", "toaster", "sink",
    "refrigerator", "book", "clock", "vase", "scissors", "teddy bear", "hair drier",
    "toothbrush",
]

CN_NAMES = {
    "person": "人", "bicycle": "自行车", "car": "汽车", "motorcycle": "摩托车",
    "airplane": "飞机", "bus": "公交车", "train": "火车", "truck": "卡车", "boat": "船",
    "traffic light": "红绿灯", "fire hydrant": "消防栓", "stop sign": "停车标志",
    "parking meter": "停车计时器", "bench": "长椅", "bird": "鸟", "cat": "猫", "dog": "狗",
    "horse": "马", "sheep": "羊", "cow": "牛", "elephant": "大象", "bear": "熊",
    "zebra": "斑马", "giraffe": "长颈鹿", "backpack": "背包", "umbrella": "伞",
    "handbag": "手提包", "tie": "领带", "suitcase": "行李箱", "frisbee": "飞盘",
    "skis": "滑雪板", "snowboard": "单板", "sports ball": "球", "kite": "风筝",
    "baseball bat": "棒球棒", "baseball glove": "棒球手套", "skateboard": "滑板",
    "surfboard": "冲浪板", "tennis racket": "网球拍", "bottle": "瓶子", "wine glass": "酒杯",
    "cup": "杯子", "fork": "叉子", "knife": "刀", "spoon": "勺子", "bowl": "碗",
    "banana": "香蕉", "apple": "苹果", "sandwich": "三明治", "orange": "橙子",
    "broccoli": "西兰花", "carrot": "胡萝卜", "hot dog": "热狗", "pizza": "披萨",
    "donut": "甜甜圈", "cake": "蛋糕", "chair": "椅子", "couch": "沙发",
    "potted plant": "盆栽", "bed": "床", "dining table": "餐桌", "toilet": "马桶",
    "tv": "电视", "laptop": "笔记本电脑", "mouse": "鼠标", "remote": "遥控器",
    "keyboard": "键盘", "cell phone": "手机", "microwave": "微波炉", "oven": "烤箱",
    "toaster": "烤面包机", "sink": "水槽", "refrigerator": "冰箱", "book": "书",
    "clock": "时钟", "vase": "花瓶", "scissors": "剪刀", "teddy bear": "玩具熊",
    "hair drier": "吹风机", "toothbrush": "牙刷",
}


def letterbox(img, new_size=640, color=(114, 114, 114)):
    """Resize keeping aspect ratio with proper resampling, then pad to a square.

    img: HxWx3 uint8 numpy array.
    Returns (padded, ratio, pad_left, pad_top).
    """
    h, w = img.shape[:2]
    r = min(new_size / h, new_size / w)
    nh, nw = max(1, int(round(h * r))), max(1, int(round(w * r)))

    if (nh, nw) != (h, w):
        # Upscaling small images with nearest-neighbour destroys the object
        # structure; LANCZOS keeps it. Downscaling is better served by
        # BILINEAR (cheaper, and area-averaging avoids aliasing).
        resample = Image.LANCZOS if r > 1.0 else Image.BILINEAR
        img = np.array(Image.fromarray(img).resize((nw, nh), resample))

    top = (new_size - nh) // 2
    left = (new_size - nw) // 2
    out = np.full((new_size, new_size, 3), color, dtype=np.uint8)
    out[top:top + nh, left:left + nw] = img
    return out, r, left, top


def nms(boxes, scores, iou_thres=0.45):
    """boxes: Nx4 (x1,y1,x2,y2). Returns kept indices."""
    if len(boxes) == 0:
        return []
    x1, y1, x2, y2 = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]
    areas = (x2 - x1) * (y2 - y1)
    order = scores.argsort()[::-1]
    keep = []
    while order.size > 0:
        i = order[0]
        keep.append(int(i))
        if order.size == 1:
            break
        xx1 = np.maximum(x1[i], x1[order[1:]])
        yy1 = np.maximum(y1[i], y1[order[1:]])
        xx2 = np.minimum(x2[i], x2[order[1:]])
        yy2 = np.minimum(y2[i], y2[order[1:]])
        w = np.maximum(0.0, xx2 - xx1)
        h = np.maximum(0.0, yy2 - yy1)
        inter = w * h
        iou = inter / (areas[i] + areas[order[1:]] - inter + 1e-9)
        order = order[1:][iou <= iou_thres]
    return keep


class YoloOnnx:
    def __init__(self, model_path, threads=8):
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = max(1, int(threads))
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        self.sess = ort.InferenceSession(model_path, opts, providers=["CPUExecutionProvider"])
        self.inp = self.sess.get_inputs()[0]
        self.in_name = self.inp.name
        self.in_size = int(self.inp.shape[2]) if isinstance(self.inp.shape[2], int) else 640
        self.out_name = self.sess.get_outputs()[0].name

    def detect(self, rgb, conf=0.25, iou=0.45, max_det=300):
        """rgb: HxWx3 uint8. Returns list of dicts with xyxy in original pixels."""
        h0, w0 = rgb.shape[:2]
        padded, r, left, top = letterbox(rgb, self.in_size)
        x = padded.astype(np.float32) / 255.0
        x = np.transpose(x, (2, 0, 1))[None, ...]

        out = self.sess.run([self.out_name], {self.in_name: x})[0]
        # YOLOv8: (1, 84, 8400) -> (8400, 84)
        pred = out[0]
        if pred.shape[0] < pred.shape[1]:
            pred = pred.T
        boxes_xywh = pred[:, :4]
        cls_scores = pred[:, 4:]

        class_ids = cls_scores.argmax(axis=1)
        scores = cls_scores[np.arange(len(cls_scores)), class_ids]
        mask = scores >= conf
        if not mask.any():
            return []
        boxes_xywh = boxes_xywh[mask]
        scores = scores[mask]
        class_ids = class_ids[mask]

        cx, cy, bw, bh = boxes_xywh[:, 0], boxes_xywh[:, 1], boxes_xywh[:, 2], boxes_xywh[:, 3]
        x1 = cx - bw / 2
        y1 = cy - bh / 2
        x2 = cx + bw / 2
        y2 = cy + bh / 2
        boxes = np.stack([x1, y1, x2, y2], axis=1)

        dets = []
        for cid in np.unique(class_ids):
            sel = class_ids == cid
            keep = nms(boxes[sel], scores[sel], iou)
            idx = np.where(sel)[0][keep]
            for i in idx:
                bx = boxes[i]
                # undo letterbox
                ox1 = float(np.clip((bx[0] - left) / r, 0, w0))
                oy1 = float(np.clip((bx[1] - top) / r, 0, h0))
                ox2 = float(np.clip((bx[2] - left) / r, 0, w0))
                oy2 = float(np.clip((bx[3] - top) / r, 0, h0))
                name = COCO_NAMES[int(cid)] if int(cid) < len(COCO_NAMES) else str(int(cid))
                dets.append({
                    "name": name,
                    "name_cn": CN_NAMES.get(name, name),
                    "score": round(float(scores[i]), 4),
                    "bbox_xyxy": [round(ox1, 1), round(oy1, 1), round(ox2, 1), round(oy2, 1)],
                })
        dets.sort(key=lambda d: -d["score"])
        return dets[:max_det]
