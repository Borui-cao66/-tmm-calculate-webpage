"""TMM 算法测试：解析 Fresnel 对比、能量守恒、斜入射偏振。"""

from __future__ import annotations

import numpy as np
import pytest

from app.algorithms.tmm import STABILITY_TOL_DEFAULT, stability_check, tmm_rt


def _fresnel_single_layer(
    n0: float,
    n1: complex,
    n2: float,
    d_nm: float,
    wavelength_nm: float,
) -> tuple[float, float]:
    """单层膜解析 Fresnel 公式（垂直入射）。"""
    r01 = (n0 - n1) / (n0 + n1)
    r12 = (n1 - n2) / (n1 + n2)
    delta = 2.0 * np.pi * n1 * d_nm / wavelength_nm
    r = (r01 + r12 * np.exp(2j * delta)) / (1 + r01 * r12 * np.exp(2j * delta))
    t01 = 2.0 * n0 / (n0 + n1)
    t12 = 2.0 * n1 / (n1 + n2)
    t = t01 * t12 * np.exp(1j * delta) / (1 + r01 * r12 * np.exp(2j * delta))
    r_value = abs(r) ** 2
    t_value = (n2 / n0) * abs(t) ** 2
    return float(r_value), float(t_value)


def test_no_layers_air_glass_interface() -> None:
    """无膜层：裸界面 R = |(1-1.5)/(1+1.5)|² = 0.04。"""
    r, t, a = tmm_rt([], [], 600.0)
    assert r == pytest.approx(0.04, abs=1e-12)
    assert t == pytest.approx(0.96, abs=1e-12)
    assert a == pytest.approx(0.0, abs=1e-12)
    assert r + t + a == pytest.approx(1.0, abs=1e-12)


def test_single_layer_vs_fresnel_quarter_wave() -> None:
    """单层 λ/4 膜：与解析 Fresnel 公式一致（误差 < 1e-6）。"""
    n1 = 1.5 + 0.0j
    d = 150.0  # nm
    wavelength = 600.0  # nm
    r_ref, t_ref = _fresnel_single_layer(1.0, n1, 1.5, d, wavelength)
    r, t, a = tmm_rt([n1], [d], wavelength)
    assert r == pytest.approx(r_ref, abs=1e-6)
    assert t == pytest.approx(t_ref, abs=1e-6)
    assert a == pytest.approx(0.0, abs=1e-9)


def test_single_layer_vs_fresnel_absorbing() -> None:
    """吸收单层膜与解析 Fresnel 公式一致。"""
    n1 = 2.0 + 0.1j
    d = 200.0
    wavelength = 700.0
    r_ref, t_ref = _fresnel_single_layer(1.0, n1, 1.5, d, wavelength)
    r, t, a = tmm_rt([n1], [d], wavelength)
    assert r == pytest.approx(r_ref, abs=1e-6)
    assert t == pytest.approx(t_ref, abs=1e-6)
    assert a == pytest.approx(1.0 - r_ref - t_ref, abs=1e-9)


def test_energy_conservation_random_stack() -> None:
    """随机多层 stack：R+T+A = 1（±1e-10）。"""
    rng = np.random.default_rng(42)
    for _ in range(5):
        n = 1.5 + rng.uniform(0.0, 0.3) * 1j
        layers = [complex(n.real, n.imag) for _ in range(3)]
        thicknesses = [float(t) for t in rng.uniform(50.0, 500.0, 3)]
        r, t, a = tmm_rt(layers, thicknesses, 800.0)
        assert r + t + a == pytest.approx(1.0, abs=1e-10)
        assert 0.0 <= r <= 1.0
        assert 0.0 <= t <= 1.0


def test_absorbing_layer_has_positive_absorption() -> None:
    """厚吸收层 A 显著大于 0。"""
    _, _, a = tmm_rt([1.5 + 0.2j], [5000.0], 600.0)
    assert a > 0.3


def test_transparent_layer_no_absorption() -> None:
    """全部无吸收层：A ≈ 0。"""
    layers = [1.5 + 0.0j, 2.0 + 0.0j, 1.4 + 0.0j]
    thicknesses = [100.0, 200.0, 150.0]
    _, _, a = tmm_rt(layers, thicknesses, 900.0)
    assert a == pytest.approx(0.0, abs=1e-9)


def test_oblique_zero_equals_normal() -> None:
    """θ=0 时 s/p 均与垂直入射一致。"""
    layers = [1.5 + 0.01j, 2.0 + 0.0j]
    thicknesses = [150.0, 200.0]
    r_n, t_n, _ = tmm_rt(layers, thicknesses, 650.0, angle_deg=0.0, polarization="s")
    r_s, _, _ = tmm_rt(layers, thicknesses, 650.0, angle_deg=0.0, polarization="s")
    _, t_p, _ = tmm_rt(layers, thicknesses, 650.0, angle_deg=0.0, polarization="p")
    assert r_s == pytest.approx(r_n, abs=1e-12)
    assert t_p == pytest.approx(t_n, abs=1e-12)


def test_oblique_45_s_and_p_differ() -> None:
    """θ=45° 时 R_s ≠ R_p（物理合理）。"""
    layers = [1.5 + 0.0j]
    thicknesses = [200.0]
    r_s, _, _ = tmm_rt(layers, thicknesses, 600.0, angle_deg=45.0, polarization="s")
    r_p, _, _ = tmm_rt(layers, thicknesses, 600.0, angle_deg=45.0, polarization="p")
    assert abs(r_s - r_p) > 1e-6


def test_oblique_conservation() -> None:
    """斜入射 s/p 均满足 R+T+A=1。"""
    layers = [1.5 + 0.05j, 1.8 + 0.0j]
    thicknesses = [120.0, 180.0]
    for pol in ("s", "p"):
        r, t, a = tmm_rt(layers, thicknesses, 700.0, angle_deg=30.0, polarization=pol)
        assert r + t + a == pytest.approx(1.0, abs=1e-9)


def test_input_validation() -> None:
    with pytest.raises(ValueError):
        tmm_rt([1.5j], [100.0, 200.0], 600.0)  # 长度不一致
    with pytest.raises(ValueError):
        tmm_rt([1.5j], [100.0], -600.0)  # 波长为负
    with pytest.raises(ValueError):
        tmm_rt([1.5j], [100.0], 600.0, angle_deg=95.0)
    with pytest.raises(ValueError):
        tmm_rt([1.5j], [100.0], 600.0, polarization="x")


# ---- T2.4 稳定性自检 -----------------------------------------------------------


def test_stability_check_valid() -> None:
    """正常结果判定为稳定，原因字符串为空。"""
    ok, reason = stability_check(0.04, 0.96, 0.0)
    assert ok is True
    assert reason == ""
    # 微小数值误差（A 略为负）不应误判
    ok2, _ = stability_check(0.04, 0.9599999999, -1e-11)
    assert ok2 is True


def test_stability_check_tol_default() -> None:
    assert STABILITY_TOL_DEFAULT == 0.005


def test_stability_check_nonfinite() -> None:
    """NaN/Inf 结果标记不稳定。"""
    ok, reason = stability_check(float("nan"), 0.5, 0.5)
    assert ok is False
    assert "非有限" in reason
    ok2, _ = stability_check(0.5, float("inf"), 0.5)
    assert ok2 is False


def test_stability_check_negative() -> None:
    """负值（R/T/A<0）标记不稳定。"""
    ok, reason = stability_check(1.1, 0.0, -0.1)
    assert ok is False
    assert "负值" in reason
    ok2, _ = stability_check(-0.01, 0.5, 0.51)
    assert ok2 is False


def test_stability_check_conservation_violation() -> None:
    """|R+T+A−1| 超过容差标记不稳定。"""
    ok, reason = stability_check(0.4, 0.4, 0.1, tol=0.005)  # 和=0.9
    assert ok is False
    assert "守恒" in reason
    # 容差放宽后通过
    ok2, _ = stability_check(0.4, 0.4, 0.1, tol=0.2)
    assert ok2 is True


def test_strong_absorption_triggers_unstable() -> None:
    """强吸收厚层：传播矩阵 e 指数溢出导致非有限，正确触发不稳定标记。"""
    with np.errstate(over="ignore", invalid="ignore"):
        r, t, a = tmm_rt([1.5 + 5.0j], [1_000_000.0], 500.0)
    ok, reason = stability_check(r, t, a)
    assert ok is False
    assert "非有限" in reason
