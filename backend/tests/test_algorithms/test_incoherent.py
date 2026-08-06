"""无干涉近似兜底算法测试：解析平均关系、强吸收一致性、守恒。"""

from __future__ import annotations

import numpy as np
import pytest

from app.algorithms.incoherent import incoherent_rt
from app.algorithms.tmm import stability_check, tmm_rt


def test_no_layers_interface() -> None:
    """无膜层：裸界面 R=0.04, T=0.96。"""
    r, t, a = incoherent_rt([], [], 600.0)
    assert r == pytest.approx(0.04, abs=1e-12)
    assert t == pytest.approx(0.96, abs=1e-12)
    assert a == pytest.approx(0.0, abs=1e-12)


def test_single_layer_transparent_cycle_average() -> None:
    """透明单层：无干涉 R 等于相干 R 在四分之一干涉周期上的平均（解析恒等）。

    相干 R 随相位以 cos(2δ) 振荡，R(δ) 与 R(δ+π/2) 的平均恰为无干涉值。
    """
    n1 = 1.5 + 0.0j
    wavelength = 600.0
    for d in (150.0, 200.0, 333.0):
        d_shift = d + wavelength / (4.0 * n1.real)
        r1, _, _ = tmm_rt([n1], [d], wavelength)
        r2, _, _ = tmm_rt([n1], [d_shift], wavelength)
        r_incoh, _, _ = incoherent_rt([n1], [d], wavelength)
        assert r_incoh == pytest.approx((r1 + r2) / 2.0, abs=1e-9)


def test_single_layer_strong_absorption_matches_coherent() -> None:
    """强吸收单层（干涉被抑制）：无干涉近似与相干 TMM 数值一致（±1e-3）。"""
    n1 = 1.5 + 0.5j
    r_c, t_c, a_c = tmm_rt([n1], [2000.0], 600.0)
    r_i, t_i, a_i = incoherent_rt([n1], [2000.0], 600.0)
    assert r_i == pytest.approx(r_c, abs=1e-3)
    assert t_i == pytest.approx(t_c, abs=1e-3)
    assert a_i == pytest.approx(a_c, abs=1e-3)


def test_multilayer_bounds_and_conservation() -> None:
    """多层用例：R/T 在 [0,1]，R+T+A=1（±1e-9）。"""
    layers = [1.5 + 0.05j, 2.0 + 0.0j, 1.4 + 0.01j]
    thicknesses = [120.0, 200.0, 150.0]
    r, t, a = incoherent_rt(layers, thicknesses, 700.0)
    assert 0.0 <= r <= 1.0
    assert 0.0 <= t <= 1.0
    assert r + t + a == pytest.approx(1.0, abs=1e-9)
    ok, _ = stability_check(r, t, a)
    assert ok is True


def test_oblique_conservation() -> None:
    """斜入射 s/p：结果有限且守恒。"""
    layers = [1.5 + 0.05j, 1.8 + 0.0j]
    thicknesses = [120.0, 180.0]
    for angle in (15.0, 45.0):
        for pol in ("s", "p"):
            r, t, a = incoherent_rt(
                layers, thicknesses, 700.0, angle_deg=angle, polarization=pol
            )
            assert all(np.isfinite(v) for v in (r, t, a))
            assert r + t + a == pytest.approx(1.0, abs=1e-9)
            assert 0.0 <= r <= 1.0
            assert 0.0 <= t <= 1.0


def test_input_validation() -> None:
    with pytest.raises(ValueError):
        incoherent_rt([1.5j], [100.0, 200.0], 600.0)
    with pytest.raises(ValueError):
        incoherent_rt([1.5j], [100.0], -600.0)
    with pytest.raises(ValueError):
        incoherent_rt([1.5j], [100.0], 600.0, angle_deg=95.0)
    with pytest.raises(ValueError):
        incoherent_rt([1.5j], [100.0], 600.0, polarization="x")
