"""统一多模型适配层。

所有适配器默认关闭；只有显式 enabled=true 才会在 predict/probe 时 lazy import。
本模块不安装依赖、不下载权重，也不把可选后端失败抛给主流程。
"""
from __future__ import annotations

import importlib
import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Mapping, Optional, Type


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "configs" / "model_zoo.json"


def _as_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().casefold() in {"1", "true", "yes", "on"}
    return False


def _unit_float(value: Any) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(number):
        return 0.0
    return max(0.0, min(1.0, number))


def _plain(value: Any) -> Any:
    """不依赖 numpy/torch，把常见张量转成可 JSON 序列化的值。"""
    if value is None or isinstance(value, (str, bool, int, float)):
        return value
    if hasattr(value, "tolist"):
        try:
            return _plain(value.tolist())
        except Exception:  # noqa: BLE001 - 非张量对象继续走通用转换
            pass
    if isinstance(value, Mapping):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    return str(value)


def _bbox(value: Any) -> Optional[List[float]]:
    values = _plain(value)
    if isinstance(values, list) and len(values) == 1 and isinstance(values[0], list):
        values = values[0]
    if not isinstance(values, list) or len(values) != 4:
        return None
    try:
        coordinates = [float(item) for item in values]
    except (TypeError, ValueError):
        return None
    if not all(math.isfinite(item) for item in coordinates):
        return None
    if coordinates[2] <= coordinates[0] or coordinates[3] <= coordinates[1]:
        return None
    return coordinates


@dataclass
class VisionDetection:
    """统一检测结果；bbox 为像素坐标 xyxy，mask 为可选二维数组。"""

    label: str
    confidence: float = 0.0
    bbox: Optional[List[float]] = None
    mask: Any = None
    source: str = ""
    model: str = ""
    version: str = ""

    def __post_init__(self) -> None:
        self.label = "" if self.label is None else str(self.label).strip()
        self.confidence = _unit_float(self.confidence)
        self.bbox = _bbox(self.bbox)
        self.mask = _plain(self.mask)
        self.source = "" if self.source is None else str(self.source)
        self.model = "" if self.model is None else str(self.model)
        self.version = "" if self.version is None else str(self.version)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "label": self.label,
            "confidence": self.confidence,
            "bbox": self.bbox,
            "mask": self.mask,
            "source": self.source,
            "model": self.model,
            "version": self.version,
        }


@dataclass
class VisionResult:
    """status=ok|unavailable；不可用原因只放 reason，不伪装成空检测。"""

    status: str
    detections: List[VisionDetection] = field(default_factory=list)
    reason: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status,
            "detections": [item.to_dict() for item in self.detections],
            "reason": self.reason,
        }


def unavailable(reason: str) -> VisionResult:
    return VisionResult(status="unavailable", reason=reason)


class BaseVisionAdapter:
    """适配器基类；真实推理在子类中实现，失败一律降级为 unavailable。"""

    name = ""
    default_model = ""
    dependency_module = ""
    requires_weights = True

    def __init__(
        self,
        config: Optional[Mapping[str, Any]] = None,
        project_root: Optional[Path] = None,
        backend_factory: Optional[Callable[[], Any]] = None,
    ):
        self.config = dict(config or {})
        self.project_root = Path(project_root or PROJECT_ROOT)
        self.enabled = _as_bool(self.config.get("enabled", False))
        self.model = str(self.config.get("model") or self.default_model)
        self.version = str(self.config.get("version") or "")
        self.weights_path = self._resolve_weights(self.config.get("weights_path"))
        self._backend_factory = backend_factory
        self._backend: Any = None

    def _resolve_weights(self, value: Any) -> Optional[Path]:
        if not value:
            return None
        path = Path(str(value)).expanduser()
        return path if path.is_absolute() else self.project_root / path

    def _weight_error(self) -> str:
        if not self.requires_weights:
            return ""
        if self.weights_path is None:
            return "weights_path is required"
        if not self.weights_path.is_file():
            return f"weights not found: {self.weights_path}"
        return ""

    def _import_backend(self) -> Any:
        if not self.dependency_module:
            raise NotImplementedError(f"{self.name} dependency_module is not configured")
        return importlib.import_module(self.dependency_module)

    def _get_backend(self) -> Any:
        if self._backend is None:
            backend = self._backend_factory() if self._backend_factory else self._import_backend()
            if backend is None:
                raise RuntimeError("backend factory returned None")
            self._backend = backend
        return self._backend

    def _predict(self, backend: Any, image_path: Path, **kwargs: Any) -> Any:
        predict = getattr(backend, "predict", None)
        if not callable(predict):
            raise NotImplementedError(f"{self.name} adapter skeleton: inference not implemented")
        return predict(image_path, **kwargs)

    def _normalize_one(self, row: Any) -> Optional[VisionDetection]:
        if not isinstance(row, Mapping):
            return None
        label = row.get("label", row.get("class_name", row.get("name")))
        if label is None or not str(label).strip():
            return None
        return VisionDetection(
            label=label,
            confidence=row.get("confidence", row.get("score", 0.0)),
            bbox=row.get("bbox", row.get("bbox_xyxy", row.get("xyxy"))),
            mask=row.get("mask", row.get("masks")),
            source=self.name,
            model=self.model,
            version=self.version,
        )

    def _normalize(self, raw: Any) -> List[VisionDetection]:
        if raw is None or isinstance(raw, (str, bytes)):
            return []
        if isinstance(raw, Mapping):
            if "detections" in raw:
                raw = raw.get("detections")
            elif "results" in raw:
                raw = raw.get("results")
            else:
                raw = [raw]
        if raw is None:
            return []
        if isinstance(raw, Mapping):
            rows = [raw]
        else:
            try:
                rows = list(raw)
            except TypeError:
                rows = [raw]
        detections = [self._normalize_one(row) for row in rows]
        return [item for item in detections if item is not None]

    def predict(self, image_path: Path, **kwargs: Any) -> VisionResult:
        if not self.enabled:
            return unavailable("disabled")
        weight_error = self._weight_error()
        if weight_error:
            return unavailable(weight_error)
        try:
            backend = self._get_backend()
        except ImportError as exc:
            return unavailable(f"missing dependency: {exc}")
        except Exception as exc:  # noqa: BLE001 - 可选后端不能阻断主流程
            return unavailable(f"backend unavailable: {exc}")
        try:
            detections = self._normalize(self._predict(backend, image_path, **kwargs))
        except NotImplementedError as exc:
            return unavailable(str(exc))
        except Exception as exc:  # noqa: BLE001 - 推理失败同样不能阻断主流程
            return unavailable(f"inference failed: {exc}")
        return VisionResult(status="ok", detections=detections)

    def probe(self) -> VisionResult:
        """检查开关、权重、依赖和推理入口；不执行推理。"""
        if not self.enabled:
            return unavailable("disabled")
        weight_error = self._weight_error()
        if weight_error:
            return unavailable(weight_error)
        try:
            backend = self._get_backend()
        except ImportError as exc:
            return unavailable(f"missing dependency: {exc}")
        except Exception as exc:  # noqa: BLE001
            return unavailable(f"backend unavailable: {exc}")
        if not callable(getattr(backend, "predict", None)):
            return unavailable(f"{self.name} adapter skeleton: inference not implemented")
        return VisionResult(status="ok", reason="ready")


class GroundingDINOAdapter(BaseVisionAdapter):
    name = "grounding_dino"
    default_model = "grounding-dino"
    dependency_module = "groundingdino"


class SAM2Adapter(BaseVisionAdapter):
    name = "sam2"
    default_model = "sam-2"
    dependency_module = "sam2"


class RFDETRAdapter(BaseVisionAdapter):
    name = "rf_detr"
    default_model = "rf-detr"
    dependency_module = "rfdetr"


class Qwen3VLAdapter(BaseVisionAdapter):
    name = "qwen3_vl"
    default_model = "user-configured"
    dependency_module = "llm"
    requires_weights = False

    def __init__(self, *args: Any, **kwargs: Any):
        super().__init__(*args, **kwargs)
        # 只允许用户现有 LLM 配置；忽略 model_zoo 中的 model/weights 覆盖。
        self.model = "user-configured"
        self.version = "user-configured"
        self.weights_path = None

    def _import_backend(self) -> Any:
        llm = importlib.import_module("llm")
        settings = llm.load_llm_settings(self.project_root)
        if not settings.get("api_key"):
            raise RuntimeError("Qwen3-VL requires the user's configured API key")
        self.model = str(settings.get("model") or "user-configured")
        kwargs: Dict[str, Any] = {
            "api_key": settings["api_key"],
            "base_url": settings["base_url"],
            "model": self.model,
        }
        # provider 必须一起传：自定义 Anthropic 兼容代理的域名通常不含
        # anthropic.com，OpenAICompatibleVisionLLM.__new__ 只有拿到 provider
        # 才能走对 Messages 协议（不传时 base_url 非空会跳过 settings 推断）。
        if settings.get("provider"):
            kwargs["provider"] = str(settings["provider"])
        return llm.OpenAICompatibleVisionLLM(
            **kwargs,
        )


class AnomalibAdapter(BaseVisionAdapter):
    name = "anomalib"
    default_model = "anomalib"
    dependency_module = "anomalib"

    def _normalize_one(self, row: Any) -> Optional[VisionDetection]:
        item = super()._normalize_one(row)
        if item is not None:
            # Anomalib 只贡献候选，绝不能直接产生 confirmed risk。
            item.label = "anomaly_candidate"
        return item


class SupervisionAdapter(BaseVisionAdapter):
    name = "supervision"
    default_model = "supervision"
    dependency_module = "supervision"
    requires_weights = False


class TrackersAdapter(BaseVisionAdapter):
    name = "trackers"
    default_model = "trackers"
    dependency_module = "trackers"
    requires_weights = False


_REGISTRY: Dict[str, Type[BaseVisionAdapter]] = {}


def register_adapter(name: str, adapter_class: Type[BaseVisionAdapter]) -> None:
    if not name or not isinstance(name, str):
        raise ValueError("adapter name must be a non-empty string")
    if not isinstance(adapter_class, type) or not issubclass(adapter_class, BaseVisionAdapter):
        raise TypeError("adapter_class must inherit BaseVisionAdapter")
    _REGISTRY[name] = adapter_class


for _adapter_class in (
    GroundingDINOAdapter,
    SAM2Adapter,
    RFDETRAdapter,
    Qwen3VLAdapter,
    AnomalibAdapter,
    SupervisionAdapter,
    TrackersAdapter,
):
    register_adapter(_adapter_class.name, _adapter_class)


def load_model_zoo_config(path: Optional[Path] = None) -> Dict[str, Any]:
    config_path = Path(path or DEFAULT_CONFIG_PATH)
    payload = json.loads(config_path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or not isinstance(payload.get("adapters", {}), dict):
        raise ValueError("model_zoo config must be an object with an adapters object")
    return payload


class ModelZoo:
    """按配置实例化已注册适配器；未知适配器调用返回 unavailable。"""

    def __init__(
        self,
        config_path: Optional[Path] = None,
        *,
        config: Optional[Mapping[str, Any]] = None,
        project_root: Optional[Path] = None,
    ):
        self.project_root = Path(project_root or PROJECT_ROOT)
        payload = dict(config) if config is not None else load_model_zoo_config(config_path)
        entries = payload.get("adapters", {})
        if not isinstance(entries, Mapping):
            raise ValueError("model_zoo adapters must be an object")
        self.config = payload
        self.adapters: Dict[str, BaseVisionAdapter] = {}
        for name, adapter_class in _REGISTRY.items():
            adapter_config = entries.get(name, {})
            if not isinstance(adapter_config, Mapping):
                raise ValueError(f"adapter config must be an object: {name}")
            self.adapters[name] = adapter_class(
                config=adapter_config,
                project_root=self.project_root,
            )

    def get_adapter(self, name: str) -> Optional[BaseVisionAdapter]:
        return self.adapters.get(name)

    def predict(self, name: str, image_path: Path, **kwargs: Any) -> VisionResult:
        adapter = self.get_adapter(name)
        if adapter is None:
            return unavailable(f"unknown adapter: {name}")
        return adapter.predict(image_path, **kwargs)

    def probe(self, name: str) -> VisionResult:
        adapter = self.get_adapter(name)
        if adapter is None:
            return unavailable(f"unknown adapter: {name}")
        return adapter.probe()


__all__ = [
    "AnomalibAdapter",
    "BaseVisionAdapter",
    "DEFAULT_CONFIG_PATH",
    "GroundingDINOAdapter",
    "ModelZoo",
    "Qwen3VLAdapter",
    "RFDETRAdapter",
    "SAM2Adapter",
    "SupervisionAdapter",
    "TrackersAdapter",
    "VisionDetection",
    "VisionResult",
    "load_model_zoo_config",
    "register_adapter",
    "unavailable",
]
