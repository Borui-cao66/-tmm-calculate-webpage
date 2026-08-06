"""热性能混合计算：总厚度、密度/比热厚度加权、串联热阻导热。

约定：内部计算统一使用 μm 为厚度单位。
"""

from __future__ import annotations

from dataclasses import dataclass, field

# 厚度单位（规范化后）→ 换算到 μm 的系数
_UNIT_FACTORS: dict[str, float] = {
    "nm": 1e-3,
    "u": 1.0,  # μm
    "mm": 1e3,
    "cm": 1e4,
    "m": 1e6,
}


def _normalize_unit(unit: str) -> str:
    """规范化单位：小写、去空格，统一 μ/µm 为 u。"""
    return (
        unit.strip().lower().replace("µ", "u").replace("μ", "u").replace("um", "u")
    )


def thickness_to_um(value: float, unit: str) -> float:
    """厚度换算到 μm；未知单位抛 ValueError。"""
    normalized = _normalize_unit(unit)
    factor = _UNIT_FACTORS.get(normalized)
    if factor is None:
        raise ValueError(
            f"不支持的厚度单位: {unit!r}（支持 nm/μm/mm/cm/m）"
        )
    return value * factor


@dataclass(frozen=True)
class ThermalInput:
    """单层热性能输入（厚度单位已统一为 μm）。

    各热参数允许 None（该层不参与对应指标加权，见 compute_thermal）。
    """

    thickness_um: float
    density: float | None = None  # kg/m³
    thermal_conductivity: float | None = None  # W/(m·K)
    specific_heat: float | None = None  # J/(kg·K)


@dataclass(frozen=True)
class ThermalResult:
    """混合计算结果。"""

    total_thickness_um: float
    density: float | None
    specific_heat: float | None
    thermal_conductivity: float | None
    coverage: dict[str, float]  # 各指标加权所覆盖的有效厚度占比
    layer_details: list[dict[str, float | None]] = field(default_factory=list)


def _weighted_average(
    layers: list[ThermalInput], attr: str
) -> tuple[float | None, float]:
    """按厚度加权平均某属性；值为 None 或 <=0 的层跳过。

    返回 (加权值, 参与加权的有效厚度)。全部无效时返回 (None, 0.0)。
    """
    total_d = 0.0
    acc = 0.0
    for layer in layers:
        value = getattr(layer, attr)
        if value is None or value <= 0:
            continue
        total_d += layer.thickness_um
        acc += layer.thickness_um * value
    if total_d <= 0:
        return None, 0.0
    return acc / total_d, total_d


def compute_thermal(layers: list[ThermalInput]) -> ThermalResult:
    """计算多层复合膜的热性能。

    - 总厚度 d = Σd_i；
    - 密度/比热按厚度加权：X = Σ(d_i·X_i)/d；
    - 导热按串联热阻：1/k = Σ(d_i/k_i)/d。
    """
    if not layers:
        raise ValueError("层列表为空")
    if any(layer.thickness_um <= 0 for layer in layers):
        raise ValueError("各层厚度必须为正")

    total = sum(layer.thickness_um for layer in layers)

    density, d_density = _weighted_average(layers, "density")
    specific_heat, d_specific = _weighted_average(layers, "specific_heat")

    # 串联热阻：1/k = Σ(d_i/k_i) / Σd_i
    total_d_k = 0.0
    acc_conductance = 0.0
    for layer in layers:
        k = layer.thermal_conductivity
        if k is None or k <= 0:
            continue
        total_d_k += layer.thickness_um
        acc_conductance += layer.thickness_um / k
    conductivity = total_d_k / acc_conductance if acc_conductance > 0 else None

    coverage = {
        "density": d_density / total if total > 0 else 0.0,
        "specific_heat": d_specific / total if total > 0 else 0.0,
        "thermal_conductivity": total_d_k / total if total > 0 else 0.0,
    }
    layer_details = [
        {
            "thickness_um": layer.thickness_um,
            "density": layer.density,
            "thermal_conductivity": layer.thermal_conductivity,
            "specific_heat": layer.specific_heat,
        }
        for layer in layers
    ]
    return ThermalResult(
        total_thickness_um=total,
        density=density,
        specific_heat=specific_heat,
        thermal_conductivity=conductivity,
        coverage=coverage,
        layer_details=layer_details,
    )
