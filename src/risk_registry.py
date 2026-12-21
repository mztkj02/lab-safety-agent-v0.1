"""统一风险类型注册表。

视觉规则、传感器融合和跟踪事件共用这里的类型定义，避免提示词白名单与
评测白名单各自维护后漂移。跟踪事件不新增风险类别，而是映射回原有视觉风险。
"""

from __future__ import annotations

from typing import Any, Mapping, Optional, Tuple


VISUAL_RISK_TYPES: Tuple[str, ...] = (
    "flammable_near_heat",
    "food_or_drink",
    "ppe_missing",
    "reagent_management",
    "spill_or_obstruction",
    "packaging_damage",
    "container_bulging",
)

SENSOR_FUSION_RISK_TYPES = frozenset({
    "gas_exposure",
    "overheating",
    "temperature_rising",
    "sensor_high_alarm",
    "visual_inferred_risk",
})

TRACKING_EVENT_TO_RISK_TYPE = {
    "restricted_area_entry": "spill_or_obstruction",
    "zone_dwell": "spill_or_obstruction",
    "path_obstruction": "spill_or_obstruction",
    "exit_blocked": "spill_or_obstruction",
    "persistent_ppe_missing": "ppe_missing",
}
TRACKING_RISK_TYPES = frozenset(TRACKING_EVENT_TO_RISK_TYPE.values())

RISK_TYPE_WHITELIST = frozenset(VISUAL_RISK_TYPES) | SENSOR_FUSION_RISK_TYPES
ALL_RISK_TYPES = VISUAL_RISK_TYPES + tuple(sorted(SENSOR_FUSION_RISK_TYPES))


def is_valid_risk_type(risk_type: Any) -> bool:
    return isinstance(risk_type, str) and risk_type in RISK_TYPE_WHITELIST


def visual_risk_types(strategy: Optional[Mapping[str, Any]] = None) -> Tuple[str, ...]:
    """返回策略启用且已注册的视觉风险类型；空/旧配置回退到完整七类。

    旧 strategy 可能用 ["normal"] 表示默认；回退行为由
    tests/test_risk_registry.py 固定，改动需单独产品决定。
    """
    configured = (strategy or {}).get("risk_types")
    if not isinstance(configured, (list, tuple)):
        return VISUAL_RISK_TYPES
    selected = tuple(dict.fromkeys(
        risk_type for risk_type in configured
        if isinstance(risk_type, str) and risk_type in VISUAL_RISK_TYPES
    ))
    return selected or VISUAL_RISK_TYPES


__all__ = [
    "ALL_RISK_TYPES",
    "RISK_TYPE_WHITELIST",
    "SENSOR_FUSION_RISK_TYPES",
    "TRACKING_EVENT_TO_RISK_TYPE",
    "TRACKING_RISK_TYPES",
    "VISUAL_RISK_TYPES",
    "is_valid_risk_type",
    "visual_risk_types",
]
