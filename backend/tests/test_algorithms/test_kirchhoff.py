"""长波发射率/吸收率测试：黑体公式、边界情况、手算积分。"""

from __future__ import annotations

import numpy as np
import pytest

from app.algorithms.kirchhoff import emissivity, planck_spectral_radiance


def _grid(band_min_nm: float = 8000.0, band_max_nm: float = 14000.0) -> np.ndarray:
    return np.linspace(band_min_nm, band_max_nm, 301)


def test_planck_positive_and_wien_peak() -> None:
    """普朗克公式正确：300K 下黑体峰值位于维恩位移定律 λmax≈9.66μm。"""
    wl = _grid()
    b = np.asarray(planck_spectral_radiance(wl, 300.0), dtype=np.float64)
    assert np.all(b > 0)
    peak = wl[np.argmax(b)]
    # 维恩位移定律：λmax = 2.898e-3 / T（米）
    assert peak == pytest.approx(2.898e-3 / 300.0 * 1e9, abs=50.0)


def test_fully_reflective_zero_emissivity() -> None:
    """全反射层（A≡0）：发射率 → 0（±1e-3）。"""
    wl = _grid()
    absorption = np.zeros_like(wl)
    eps, alpha = emissivity(wl, absorption, 300.0, 8000.0, 14000.0)
    assert eps == pytest.approx(0.0, abs=1e-3)
    assert alpha == eps


def test_fully_absorbing_one_emissivity() -> None:
    """全吸收层（A≡1）：发射率 → 1（±1e-3）。"""
    wl = _grid()
    absorption = np.ones_like(wl)
    eps, _ = emissivity(wl, absorption, 300.0, 8000.0, 14000.0)
    assert eps == pytest.approx(1.0, abs=1e-3)


def test_constant_absorption_mid_value() -> None:
    """A≡0.5：发射率精确为 0.5（±1e-9）。"""
    wl = _grid()
    absorption = 0.5 * np.ones_like(wl)
    eps, alpha = emissivity(wl, absorption, 300.0, 8000.0, 14000.0)
    assert eps == pytest.approx(0.5, abs=1e-9)
    assert alpha == pytest.approx(eps, abs=1e-12)


def test_manual_trapezoid_integration() -> None:
    """手算梯形积分：线性变化 A(λ) 在三点网格上逐项核对。"""
    wl = np.array([8000.0, 11000.0, 14000.0])
    absorption = np.array([0.1, 0.5, 0.9])
    b = np.asarray(planck_spectral_radiance(wl, 300.0), dtype=np.float64)
    # 梯形积分：∫f dx ≈ Σ (f_i + f_{i+1})/2 · Δx
    num = (absorption[0] * b[0] + absorption[1] * b[1]) / 2.0 * 3000.0
    num += (absorption[1] * b[1] + absorption[2] * b[2]) / 2.0 * 3000.0
    den = (b[0] + b[1]) / 2.0 * 3000.0 + (b[1] + b[2]) / 2.0 * 3000.0
    expected = num / den
    eps, alpha = emissivity(wl, absorption, 300.0, 8000.0, 14000.0)
    assert eps == pytest.approx(expected, abs=1e-12)
    assert alpha == pytest.approx(expected, abs=1e-12)


def test_emissivity_scalar_planck() -> None:
    """标量波长的普朗克函数返回标量。"""
    b = planck_spectral_radiance(9660.0, 300.0)
    assert isinstance(b, float)
    assert b > 0


def test_validation() -> None:
    wl = _grid()
    with pytest.raises(ValueError):
        emissivity(wl, np.ones_like(wl), 0.0, 8000.0, 14000.0)  # 温度非正
    with pytest.raises(ValueError):
        emissivity(wl, np.ones_like(wl), 300.0, 14000.0, 8000.0)  # 波段颠倒
    with pytest.raises(ValueError):
        emissivity(wl, np.ones_like(wl), 300.0, 1000.0, 2000.0)  # 波段内点不足
    with pytest.raises(ValueError):
        emissivity(wl, np.ones(5), 300.0, 8000.0, 14000.0)  # 长度不一致
    with pytest.raises(ValueError):
        planck_spectral_radiance(9660.0, -1.0)  # 温度非正
