"""V2 解析基准测试（Fresnel 公式族）。"""

from __future__ import annotations

import numpy as np
import pytest

from app.verification.cases.builtin import builtin_cases
from app.verification.reference.analytic import (
    analytic_spectrum,
    fresnel_interface,
    fresnel_multilayer,
    fresnel_single_layer,
)


def test_bare_interface_reflectance() -> None:
    """裸界面：空气→玻璃 R = |(1-1.5)/(1+1.5)|² = 0.04。"""
    r, t = fresnel_interface(1.0, 1.5 + 0.0j)
    assert abs(r) ** 2 == pytest.approx(0.04, abs=1e-12)
    assert abs(t) ** 2 * 1.5 == pytest.approx(0.96, abs=1e-9)


def test_single_layer_quarter_wave() -> None:
    """单层 λ/4 膜（n=1.5, d=150nm@600nm）与教科书公式一致。"""
    r, _, a = fresnel_single_layer(1.0, 1.5 + 0.0j, 1.5, 150.0, 600.0)
    assert r == pytest.approx(0.04, abs=1e-9)  # λ/4 时 R 与裸界面一致（n1²=n0·n2）
    assert a == pytest.approx(0.0, abs=1e-9)


def test_single_layer_transparent_no_absorption() -> None:
    """无吸收单层：A ≡ 0。"""
    for wl in (450.0, 600.0, 900.0):
        _, _, a = fresnel_single_layer(1.0, 1.5 + 0.0j, 1.5, 150.0, wl)
        assert a == pytest.approx(0.0, abs=1e-9)


def test_single_layer_absorbing() -> None:
    """吸收单层：R+T+A = 1。"""
    r, t, a = fresnel_single_layer(1.0, 2.0 + 0.1j, 1.5, 200.0, 700.0)
    assert r + t + a == pytest.approx(1.0, abs=1e-9)
    assert a > 0.0


def test_single_layer_oblique_zero_equals_normal() -> None:
    """θ=0 时 s/p 均与垂直入射一致。"""
    r0, t0, _ = fresnel_single_layer(1.0, 1.5 + 0.0j, 1.5, 150.0, 600.0)
    rs, ts, _ = fresnel_single_layer(1.0, 1.5 + 0.0j, 1.5, 150.0, 600.0,
                                     polarization="s", angle_deg=0.0)
    rp, tp, _ = fresnel_single_layer(1.0, 1.5 + 0.0j, 1.5, 150.0, 600.0,
                                     polarization="p", angle_deg=0.0)
    assert rs == pytest.approx(r0, abs=1e-12)
    assert ts == pytest.approx(t0, abs=1e-12)
    assert rp == pytest.approx(r0, abs=1e-12)
    assert tp == pytest.approx(t0, abs=1e-12)


def test_single_layer_oblique_s_p_differ() -> None:
    """θ=45° 时 R_s ≠ R_p。"""
    rs, _, _ = fresnel_single_layer(1.0, 1.5 + 0.0j, 1.5, 200.0, 600.0,
                                    polarization="s", angle_deg=45.0)
    rp, _, _ = fresnel_single_layer(1.0, 1.5 + 0.0j, 1.5, 200.0, 600.0,
                                    polarization="p", angle_deg=45.0)
    assert abs(rs - rp) > 1e-6


def test_multilayer_matches_single_layer() -> None:
    """多层特征矩阵法（1 层）与单层公式一致。"""
    n_list = [1.5 + 0.0j]
    d_list = [150.0]
    for wl in (450.0, 600.0, 900.0):
        rm, tm, am = fresnel_multilayer(n_list, d_list, 1.0, 1.5, wl)
        rs, ts, as_ = fresnel_single_layer(1.0, 1.5 + 0.0j, 1.5, 150.0, wl)
        assert rm == pytest.approx(rs, abs=1e-9)
        assert tm == pytest.approx(ts, abs=1e-9)
        assert am == pytest.approx(as_, abs=1e-9)


def test_multilayer_transparent_no_absorption() -> None:
    """多层无吸收：A ≡ 0。"""
    n_list = [2.0 + 0.0j, 1.46 + 0.0j, 2.0 + 0.0j]
    d_list = [75.0, 103.0, 75.0]
    r, t, a = fresnel_multilayer(n_list, d_list, 1.0, 1.5, 600.0)
    assert r + t == pytest.approx(1.0, abs=1e-9)
    assert a == pytest.approx(0.0, abs=1e-9)


def test_analytic_spectrum_c1() -> None:
    """C1 裸界面：全波长 R=0.04。"""
    by_id = {c.case_id: c for c in builtin_cases()}
    grid = np.linspace(400.0, 1000.0, 5)
    result = analytic_spectrum(by_id["C1"], grid)
    assert result is not None
    for r in result.reflectance:
        assert r == pytest.approx(0.04, abs=1e-9)


def test_analytic_spectrum_c2() -> None:
    """C2 单层透明膜：A ≡ 0。"""
    by_id = {c.case_id: c for c in builtin_cases()}
    grid = np.linspace(400.0, 1000.0, 5)
    result = analytic_spectrum(by_id["C2"], grid)
    assert result is not None
    for a in result.absorptance:
        assert a == pytest.approx(0.0, abs=1e-9)


def test_analytic_spectrum_c6() -> None:
    """C6 多层膜堆：有解析解且 A ≡ 0。"""
    by_id = {c.case_id: c for c in builtin_cases()}
    grid = np.linspace(400.0, 1000.0, 5)
    result = analytic_spectrum(by_id["C6"], grid)
    assert result is not None
    for a in result.absorptance:
        assert a == pytest.approx(0.0, abs=1e-9)


def test_analytic_spectrum_db_and_degrade_none() -> None:
    """数据库算例（C4/C5）与强吸收（C7）无解析解 → None。"""
    by_id = {c.case_id: c for c in builtin_cases()}
    grid = np.linspace(400.0, 1000.0, 3)
    assert analytic_spectrum(by_id["C4"], grid) is None
    assert analytic_spectrum(by_id["C5"], grid) is None
    assert analytic_spectrum(by_id["C7"], grid) is None
