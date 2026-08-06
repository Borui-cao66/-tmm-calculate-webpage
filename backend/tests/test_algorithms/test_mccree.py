"""McCree PAR 指标测试：均匀透过率恒等、曲线插值、来源标注。"""

from __future__ import annotations

import math

import numpy as np
import pytest

from app.algorithms.mccree import (
    PAR_MAX_NM,
    PAR_MIN_NM,
    RQE_POINTS,
    RQE_SOURCE,
    mccree_rqe,
    par_weighted_transmittance,
    rqe_integral,
)


def _par_grid() -> np.ndarray:
    return np.linspace(PAR_MIN_NM, PAR_MAX_NM, 601)


def test_constant_transmittance_half() -> None:
    """T≡0.5：T_PAR 与 T_PAR_w 均 ≈ 0.5（±1e-6）。"""
    wl = _par_grid()
    tr = 0.5 * np.ones_like(wl)
    t_par, t_par_w = par_weighted_transmittance(wl, tr)
    assert t_par == pytest.approx(0.5, abs=1e-6)
    assert t_par_w == pytest.approx(0.5, abs=1e-6)


def test_constant_transmittance_zero_and_one() -> None:
    """T≡0 → 两指标为 0；T≡1 → 两指标为 1。"""
    wl = _par_grid()
    t_par, t_par_w = par_weighted_transmittance(wl, np.zeros_like(wl))
    assert t_par == pytest.approx(0.0, abs=1e-9)
    assert t_par_w == pytest.approx(0.0, abs=1e-9)
    t_par, t_par_w = par_weighted_transmittance(wl, np.ones_like(wl))
    assert t_par == pytest.approx(1.0, abs=1e-9)
    assert t_par_w == pytest.approx(1.0, abs=1e-9)


def test_curve_data_consistency() -> None:
    """离散点经插值后与原值一致；峰值位于 ~620nm 且归一化。"""
    for wl, rqe in RQE_POINTS:
        assert mccree_rqe(wl) == pytest.approx(rqe, abs=1e-12)
    peak = max(RQE_POINTS, key=lambda p: p[1])
    assert peak[1] == pytest.approx(1.0, abs=1e-12)
    assert 600.0 <= peak[0] <= 650.0


def test_rqe_out_of_band_clamped() -> None:
    """越界钳制到端点值。"""
    assert mccree_rqe(350.0) == pytest.approx(RQE_POINTS[0][1], abs=1e-12)
    assert mccree_rqe(800.0) == pytest.approx(RQE_POINTS[-1][1], abs=1e-12)


def test_curve_source_attributed() -> None:
    """RQE 数据必须标注来源（数据来源要求）。"""
    assert RQE_SOURCE
    assert "McCree" in RQE_SOURCE and "1972" in RQE_SOURCE


def test_rqe_integral_positive_finite() -> None:
    """∫RQE(λ)dλ 在 400~700nm 为有限正数（T5.2 验收）。"""
    integral = rqe_integral()
    assert math.isfinite(integral)
    assert integral > 0.0
    # 与 T≡1 的加权透过率自洽：T_PAR_w = ∫RQE·1 / ∫RQE = 1
    t_par, t_par_w = par_weighted_transmittance(_par_grid(), np.ones(601))
    assert t_par == pytest.approx(1.0, abs=1e-9)
    assert t_par_w == pytest.approx(1.0, abs=1e-9)


def test_rqe_integral_range_validation() -> None:
    """非法积分区间抛 ValueError。"""
    with pytest.raises(ValueError):
        rqe_integral(700.0, 400.0)  # min > max
    with pytest.raises(ValueError):
        rqe_integral(300.0, 500.0)  # 越出 PAR 波段


def test_validation() -> None:
    wl = _par_grid()
    with pytest.raises(ValueError):
        par_weighted_transmittance(wl, np.ones(5))  # 长度不一致
    with pytest.raises(ValueError):
        # PAR 段内点不足
        par_weighted_transmittance(
            np.array([1000.0, 2000.0]), np.array([0.5, 0.5])
        )
