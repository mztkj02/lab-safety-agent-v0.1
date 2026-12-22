"""YOLO 纠错的轻量持续学习：先人工硬覆盖，积累后再微调。

边界：
- 只有 ``status=approved`` 且 reviewer 非空的纠错才会进入硬映射或训练集。
- 硬映射按名称/别名精确匹配；同一个别名指向多个 corrected_label 时弃用，
  避免互相冲突的纠正静默覆盖。
- 导出物只是增量训练片段，不包含独立测试集，也不能替代旧权重备份。
"""
from __future__ import annotations

import json
import math
import os
import re
import shutil
import tempfile
import threading
import time
import uuid
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Union


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PATH = PROJECT_ROOT / "memory" / "yolo_corrections.json"
VALID_STATUSES = {"pending", "approved", "rejected"}


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _norm_label(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip()).casefold()


def _coerce_records(source: Any) -> List["CorrectionRecord"]:
    if isinstance(source, CorrectionStore):
        return source.records()
    if isinstance(source, (str, Path)):
        return CorrectionStore(Path(source)).records()
    rows = list(source or [])
    return [row if isinstance(row, CorrectionRecord) else CorrectionRecord.from_dict(row) for row in rows]


@dataclass
class CorrectionRecord:
    """一条人工纠错；bbox 使用图像像素坐标 ``[x1, y1, x2, y2]``。"""

    image_path: str
    original_label: str
    corrected_label: str
    bbox: List[float]
    reviewer: str = ""
    timestamp: str = field(default_factory=_now)
    status: str = "pending"
    correction_id: str = field(default_factory=lambda: f"corr_{uuid.uuid4().hex[:12]}")
    aliases: List[str] = field(default_factory=list)
    reviewed_at: str = ""
    # R7-B-01：纠错必须记住来源样本/报告/帧，否则前端「本报告 pending」过滤恒真（跨报告串单）。
    sample_id: str = ""
    report_id: str = ""
    frame: str = ""

    def __post_init__(self) -> None:
        self.image_path = str(self.image_path or "").strip()
        self.original_label = str(self.original_label or "").strip()
        self.corrected_label = str(self.corrected_label or "").strip()
        self.reviewer = str(self.reviewer or "").strip()
        self.status = str(self.status or "pending").strip().lower()
        self.correction_id = str(self.correction_id or "").strip()
        if not self.correction_id:
            self.correction_id = f"corr_{uuid.uuid4().hex[:12]}"
        if not self.image_path:
            raise ValueError("image_path 不能为空")
        if not self.original_label:
            raise ValueError("original_label 不能为空")
        if not self.corrected_label:
            raise ValueError("corrected_label 不能为空")
        if self.status not in VALID_STATUSES:
            raise ValueError(f"未知纠错状态：{self.status}")
        try:
            self.bbox = [float(v) for v in self.bbox]
        except (TypeError, ValueError) as exc:
            raise ValueError("bbox 必须是四个数字") from exc
        if len(self.bbox) != 4 or not all(math.isfinite(v) for v in self.bbox):
            raise ValueError("bbox 必须是四个有限数字")
        x1, y1, x2, y2 = self.bbox
        if x2 <= x1 or y2 <= y1:
            raise ValueError("bbox 必须满足 x2 > x1 且 y2 > y1")
        self.aliases = [str(a).strip() for a in (self.aliases or []) if str(a).strip()]
        self.timestamp = str(self.timestamp or _now())
        self.reviewed_at = str(self.reviewed_at or "")
        self.sample_id = str(self.sample_id or "").strip()
        self.report_id = str(self.report_id or "").strip()
        self.frame = str(self.frame or "").strip()

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, row: Mapping[str, Any]) -> "CorrectionRecord":
        return cls(
            image_path=row.get("image_path", ""),
            original_label=row.get("original_label", ""),
            corrected_label=row.get("corrected_label", ""),
            bbox=row.get("bbox", []),
            reviewer=row.get("reviewer", ""),
            timestamp=row.get("timestamp", ""),
            status=row.get("status", "pending"),
            correction_id=row.get("correction_id") or "",
            aliases=row.get("aliases", []),
            reviewed_at=row.get("reviewed_at", ""),
            sample_id=row.get("sample_id", ""),
            report_id=row.get("report_id", ""),
            frame=row.get("frame", ""),
        )


_CS_LOCK = threading.RLock()


@contextmanager
def _correction_lock(path: Path):
    """R3-FB-09：CorrectionStore 的 load-modify-save 要跨线程 + 跨进程串行。"""
    with _CS_LOCK:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(str(path) + ".lock", os.O_CREAT | os.O_RDWR, 0o600)
        locked = False
        try:
            deadline = time.monotonic() + 10.0
            while True:
                try:
                    if os.name == "nt":
                        import msvcrt
                        os.lseek(fd, 0, os.SEEK_SET)
                        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                    else:
                        import fcntl
                        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    locked = True
                    break
                except OSError:
                    if time.monotonic() >= deadline:
                        raise RuntimeError("corrections file is busy")
                    time.sleep(0.01)
            yield
        finally:
            if locked:
                try:
                    if os.name == "nt":
                        import msvcrt
                        os.lseek(fd, 0, os.SEEK_SET)
                        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                    else:
                        import fcntl
                        fcntl.flock(fd, fcntl.LOCK_UN)
                except OSError:
                    pass
            os.close(fd)


class CorrectionStore:
    """纠错记录读写。人工确认前默认 ``pending``，不会影响识别。"""

    def __init__(self, path: Optional[Path] = None):
        self.path = Path(path or DEFAULT_PATH)

    def load(self) -> List[CorrectionRecord]:
        if not self.path.exists():
            return []
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(f"纠错记录文件损坏：{self.path}") from exc
        rows = data.get("corrections", []) if isinstance(data, dict) else data
        if not isinstance(rows, list):
            raise ValueError(f"纠错记录文件格式错误：{self.path}")
        return [CorrectionRecord.from_dict(row) for row in rows]

    def save(self, records: Iterable[CorrectionRecord]) -> None:
        payload = {
            "version": 1,
            "updated_at": _now(),
            "corrections": [record.to_dict() for record in records],
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # R3-FB-09：唯一 tmp 名，避免并发 save 互踩同一个 .tmp
        tmp = self.path.with_name(self.path.name + "." + uuid.uuid4().hex[:8] + ".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    def record(
        self,
        image_path: Union[str, Path],
        original_label: str,
        corrected_label: str,
        bbox: Sequence[float],
        reviewer: str = "",
        aliases: Optional[Iterable[str]] = None,
        sample_id: str = "",
        report_id: str = "",
        frame: str = "",
    ) -> CorrectionRecord:
        record = CorrectionRecord(
            image_path=str(image_path),
            original_label=original_label,
            corrected_label=corrected_label,
            bbox=list(bbox),
            reviewer=reviewer,
            aliases=list(aliases or []),
            sample_id=sample_id,
            report_id=report_id,
            frame=frame,
        )
        with _correction_lock(self.path):
            records = self.load()
            records.append(record)
            self.save(records)
        return record

    def _set_status(self, correction_id: str, status: str, reviewer: str) -> CorrectionRecord:
        correction_id = str(correction_id or "").strip()
        if not correction_id:
            raise ValueError("correction_id 不能为空")
        reviewer = str(reviewer or "").strip()
        if not reviewer:
            raise ValueError("人工确认必须填写 reviewer")
        with _correction_lock(self.path):
            records = self.load()
            for record in records:
                if record.correction_id == correction_id:
                    record.status = status
                    record.reviewer = reviewer
                    record.reviewed_at = _now()
                    self.save(records)
                    return record
        raise KeyError(f"找不到纠错记录：{correction_id}")

    def approve(self, correction_id: str, reviewer: str) -> CorrectionRecord:
        return self._set_status(correction_id, "approved", reviewer)

    def reject(self, correction_id: str, reviewer: str) -> CorrectionRecord:
        return self._set_status(correction_id, "rejected", reviewer)

    def records(self, status: Optional[str] = None) -> List[CorrectionRecord]:
        rows = self.load()
        if status is None:
            return rows
        return [row for row in rows if row.status == status]


def approved_records(records: Iterable[CorrectionRecord]) -> List[CorrectionRecord]:
    """保守门控：状态和确认人缺一不可。"""
    return [row for row in records if row.status == "approved" and row.reviewer.strip()]


@dataclass
class HardOverrideMap:
    mapping: Dict[str, str]

    def apply(self, label: str) -> str:
        return self.mapping.get(_norm_label(label), label)


def load_hard_overrides(source: Any) -> HardOverrideMap:
    """从纠错记录加载硬覆盖；冲突别名被丢弃，而不是“最后一条赢”。"""
    targets: Dict[str, set[str]] = {}
    displays: Dict[tuple[str, str], str] = {}
    for record in approved_records(_coerce_records(source)):
        target_key = _norm_label(record.corrected_label)
        for alias in [record.original_label, *record.aliases]:
            key = _norm_label(alias)
            if not key:
                continue
            targets.setdefault(key, set()).add(target_key)
            displays.setdefault((key, target_key), record.corrected_label)
    mapping = {
        key: displays[(key, next(iter(values)))]
        for key, values in targets.items()
        if len(values) == 1
    }
    return HardOverrideMap(mapping)


def apply_override(label: str, overrides: Union[HardOverrideMap, Mapping[str, str]]) -> str:
    if isinstance(overrides, HardOverrideMap):
        return overrides.apply(label)
    return overrides.get(_norm_label(label), label)


def _class_index(classes: Sequence[str], corrected_label: str) -> int:
    wanted = _norm_label(corrected_label)
    for idx, name in enumerate(classes):
        if _norm_label(name) == wanted:
            return idx
    raise ValueError(f"corrected_label 不在 classes 中：{corrected_label}")


def export_yolo_dataset(
    records: Any,
    output_dir: Union[str, Path],
    class_names: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """把已批准纠错导出为 Ultralytics 目录结构。

    ``class_names`` 应来自基础数据集，保证增量纠错的类别 ID 与旧模型一致。
    输出目录必须为空，防止旧标注混入本次训练片段。
    """
    rows = approved_records(_coerce_records(records))
    if not rows:
        raise ValueError("没有已批准且 reviewer 非空的纠错，未导出")

    output_dir = Path(output_dir)
    if output_dir.exists():
        if not output_dir.is_dir() or any(output_dir.iterdir()):
            raise FileExistsError(f"输出目录必须为空：{output_dir}")

    if class_names is None:
        by_norm = {_norm_label(row.corrected_label): row.corrected_label for row in rows}
        classes = [by_norm[key] for key in sorted(by_norm)]
    else:
        classes = [str(name).strip() for name in class_names if str(name).strip()]
    if not classes:
        raise ValueError("classes 不能为空")
    normalized = [_norm_label(name) for name in classes]
    if len(normalized) != len(set(normalized)):
        raise ValueError("classes 存在重复类别")

    try:
        from PIL import Image
    except ImportError as exc:  # pragma: no cover - 依赖缺失时给出明确错误
        raise RuntimeError("导出 YOLO 纠错需要 Pillow") from exc

    # 先写同级暂存目录，全部成功后再替换输出目录；失败不留半成品，重试不被挡住。
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{output_dir.name}.export-", dir=str(output_dir.parent)))
    try:
        images_dir = staging / "images" / "train"
        labels_dir = staging / "labels" / "train"
        images_dir.mkdir(parents=True, exist_ok=True)
        labels_dir.mkdir(parents=True, exist_ok=True)

        copied: Dict[Path, Path] = {}
        annotation_count = 0
        for idx, record in enumerate(rows):
            source = Path(record.image_path).expanduser()
            if not source.exists():
                raise FileNotFoundError(f"纠错图片不存在：{source}")
            with Image.open(source) as image:
                width, height = image.size
            x1, y1, x2, y2 = record.bbox
            if x1 < 0 or y1 < 0 or x2 > width or y2 > height:
                raise ValueError(f"bbox 超出图片范围：{source} {record.bbox}")

            if source not in copied:
                dest = images_dir / f"{idx:04d}_{source.name}"
                shutil.copy2(source, dest)
                copied[source] = dest
            dest = copied[source]
            class_id = _class_index(classes, record.corrected_label)
            cx = (x1 + x2) / 2 / width
            cy = (y1 + y2) / 2 / height
            bw = (x2 - x1) / width
            bh = (y2 - y1) / height
            line = f"{class_id} {cx:.6f} {cy:.6f} {bw:.6f} {bh:.6f}\n"
            with (labels_dir / f"{dest.stem}.txt").open("a", encoding="utf-8") as handle:
                handle.write(line)
            annotation_count += 1

        names = "\n".join(f"  {idx}: {json.dumps(name, ensure_ascii=False)}" for idx, name in enumerate(classes))
        (staging / "data.yaml").write_text(
            "train: images/train\n"
            "val: images/train\n"
            f"names:\n{names}\n",
            encoding="utf-8",
        )
        (staging / "classes.txt").write_text("\n".join(classes) + "\n", encoding="utf-8")
        if output_dir.exists():
            output_dir.rmdir()  # 已在入口确认是空目录；替换前再删，避免半成品残留
        staging.replace(output_dir)
        staging = None
    finally:
        if staging is not None:
            shutil.rmtree(staging, ignore_errors=True)

    data_yaml = output_dir / "data.yaml"
    return {
        "output_dir": str(output_dir),
        "data_yaml": str(data_yaml),
        "images": len(copied),
        "annotations": annotation_count,
        "classes": classes,
    }
