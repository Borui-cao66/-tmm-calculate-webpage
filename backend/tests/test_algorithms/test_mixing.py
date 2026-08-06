"""热性能混合算法测试。"""

from __future__ import annotations

import pytest

from app.algorithms.mixing import (
    ThermalInput,
    compute_thermal,
    thickness_to_um,
)


def _two_layer() -> list[ThermalInput]:
    return [
        ThermalInput(
            thickness_um=100.0,
            density=900.0,
            thermal_conductivity=0.3,
            specific_heat=2000.0,
        ),
        ThermalInput(
            thickness_um=100.0,
            density=1100.0,
            thermal_conductivity=0.5,
            specific_heat=3000.0,
        ),
    ]


def test_two_layer_hand_calculation() -> None:
    """两层加权与串联热阻手算对比（±1e-12）。"""
    result = compute_thermal(_two_layer())
    assert result.total_thickness_um == pytest.approx(200.0, abs=1e-12)
    assert result.density == pytest.approx(1000.0, abs=1e-12)
    assert result.specific_heat == pytest.approx(2500.0, abs=1e-12)
    # 1/k = (100/0.3 + 100/0.5)/200 = 2.666666...
    assert result.thermal_conductivity == pytest.approx(0.375, abs=1e-12)


def test_uneven_thickness_weighting() -> None:
    """厚度权重正确：层厚不同时加权结果偏向厚层。"""
    result = compute_thermal(
        [
            ThermalInput(thickness_um=300.0, density=1000.0),
            ThermalInput(thickness_um=100.0, density=2000.0),
        ]
    )
    assert result.density == pytest.approx(1250.0, abs=1e-12)


def test_unit_conversion() -> None:
    """nm/μm/mm 单位换算正确。"""
    assert thickness_to_um(500000.0, "nm") == pytest.approx(500.0)
    assert thickness_to_um(100.0, "μm") == pytest.approx(100.0)
    assert thickness_to_um(0.1, "mm") == pytest.approx(100.0)
    # μ 变体（micro sign / greek mu / um）均识别
    assert thickness_to_um(50.0, "µm") == pytest.approx(50.0)
    assert thickness_to_um(50.0, "um") == pytest.approx(50.0)
    assert thickness_to_um(50.0, "UM") == pytest.approx(50.0)


def test_unit_conversion_unknown_raises() -> None:
    with pytest.raises(ValueError):
        thickness_to_um(1.0, "inch")


def test_missing_params_skipped_with_coverage() -> None:
    """缺参数层不参与对应指标加权，coverage 记录有效占比。"""
    result = compute_thermal(
        [
            ThermalInput(thickness_um=100.0, density=1000.0),
            ThermalInput(thickness_um=300.0),  # 全部热参数缺失
        ]
    )
    assert result.total_thickness_um == pytest.approx(400.0)
    assert result.density == pytest.approx(1000.0)
    assert result.specific_heat is None
    assert result.thermal_conductivity is None
    assert result.coverage["density"] == pytest.approx(0.25)
    assert result.coverage["specific_heat"] == pytest.approx(0.0)


def test_empty_layers_raises() -> None:
    with pytest.raises(ValueError):
        compute_thermal([])


def test_negative_thickness_raises() -> None:
    with pytest.raises(ValueError):
        compute_thermal([ThermalInput(thickness_um=-1.0)])


def test_single_layer_identity() -> None:
    """单层结果等于该层自身。"""
    result = compute_thermal(
        [
            ThermalInput(
                thickness_um=50.0,
                density=920.0,
                thermal_conductivity=0.33,
                specific_heat=2300.0,
            )
        ]
    )
    assert result.density == pytest.approx(920.0)
    assert result.thermal_conductivity == pytest.approx(0.33)
    assert result.specific_heat == pytest.approx(2300.0)
    assert result.coverage["density"] == pytest.approx(1.0)
