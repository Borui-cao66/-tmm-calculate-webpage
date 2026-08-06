"""S-matrix 兜底算法测试：与 TMM 一致性、病态用例稳定性。"""

from __future__ import annotations

import numpy as np
import pytest

from app.algorithms.smatrix import smatrix_rt
from app.algorithms.tmm import stability_check, tmm_rt


def test_smatrix_no_layers_interface() -> None:
    """无膜层：裸界面 R=0.04, T=0.96。"""
    r, t, a = smatrix_rt([], [], 600.0)
    assert r == pytest.approx(0.04, abs=1e-12)
    assert t == pytest.approx(0.96, abs=1e-12)
    assert a == pytest.approx(0.0, abs=1e-12)


def test_smatrix_matches_tmm_single_layer() -> None:
    """单层透明膜：S-matrix 与 TMM 结果一致（±1e-8）。"""
    layers = [1.5 + 0.0j]
    thicknesses = [150.0]
    r1, t1, a1 = tmm_rt(layers, thicknesses, 600.0)
    r2, t2, a2 = smatrix_rt(layers, thicknesses, 600.0)
    assert r2 == pytest.approx(r1, abs=1e-8)
    assert t2 == pytest.approx(t1, abs=1e-8)
    assert a2 == pytest.approx(a1, abs=1e-8)


def test_smatrix_matches_tmm_multilayer_absorbing() -> None:
    """多层含吸收 stack：S-matrix 与 TMM 一致（±1e-8）。"""
    cases = [
        ([1.5 + 0.05j, 2.0 + 0.0j, 1.4 + 0.01j], [120.0, 200.0, 150.0], 700.0),
        ([1.8 + 0.0j, 1.5 + 0.02j, 2.2 + 0.1j], [250.0, 100.0, 80.0], 800.0),
        ([1.3 + 0.0j] * 5, [100.0, 100.0, 100.0, 100.0, 100.0], 500.0),
    ]
    for layers, thicknesses, wavelength in cases:
        r1, t1, a1 = tmm_rt(layers, thicknesses, wavelength)
        r2, t2, a2 = smatrix_rt(layers, thicknesses, wavelength)
        assert r2 == pytest.approx(r1, abs=1e-8)
        assert t2 == pytest.approx(t1, abs=1e-8)
        assert a2 == pytest.approx(a1, abs=1e-8)


def test_smatrix_matches_tmm_oblique() -> None:
    """斜入射 s/p 偏振：S-matrix 与 TMM 一致（±1e-8）。"""
    layers = [1.5 + 0.1j, 1.8 + 0.0j]
    thicknesses = [120.0, 180.0]
    for angle in (15.0, 45.0):
        for pol in ("s", "p"):
            r1, t1, a1 = tmm_rt(
                layers, thicknesses, 700.0, angle_deg=angle, polarization=pol
            )
            r2, t2, a2 = smatrix_rt(
                layers, thicknesses, 700.0, angle_deg=angle, polarization=pol
            )
            assert r2 == pytest.approx(r1, abs=1e-8)
            assert t2 == pytest.approx(t1, abs=1e-8)
            assert a2 == pytest.approx(a1, abs=1e-8)


def test_smatrix_pathological_thick_absorbing() -> None:
    """病态用例（强吸收厚层）：TMM 溢出为 NaN，S-matrix 结果有限且守恒。

    物理上厚吸收层 R→|r01|²、T→0、A→1−R；S-matrix 只含衰减因子，保持稳定。
    """
    layers = [1.5 + 1.0j]
    thicknesses = [100_000.0]
    wavelength = 500.0
    with np.errstate(over="ignore", invalid="ignore"):
        r1, t1, a1 = tmm_rt(layers, thicknesses, wavelength)
        r2, t2, a2 = smatrix_rt(layers, thicknesses, wavelength)
    # TMM 不稳定：触发稳定性自检标记
    ok_tmm, _ = stability_check(r1, t1, a1)
    assert ok_tmm is False
    # S-matrix 有限且守恒
    assert all(np.isfinite(v) for v in (r2, t2, a2))
    assert r2 + t2 + a2 == pytest.approx(1.0, abs=1e-9)
    assert 0.0 <= r2 <= 1.0
    assert 0.0 <= t2 <= 1.0
    ok_smtx, _ = stability_check(r2, t2, a2)
    assert ok_smtx is True
    # 物理极限：R→|r01|² = 0.1724…
    r01 = abs((1.0 - layers[0]) / (1.0 + layers[0])) ** 2
    assert r2 == pytest.approx(r01, abs=1e-6)
    assert a2 == pytest.approx(1.0 - r01, abs=1e-6)


def test_smatrix_input_validation() -> None:
    with pytest.raises(ValueError):
        smatrix_rt([1.5j], [100.0, 200.0], 600.0)  # 长度不一致
    with pytest.raises(ValueError):
        smatrix_rt([1.5j], [100.0], -600.0)  # 波长为负
    with pytest.raises(ValueError):
        smatrix_rt([1.5j], [100.0], 600.0, angle_deg=95.0)
    with pytest.raises(ValueError):
        smatrix_rt([1.5j], [100.0], 600.0, polarization="x")
