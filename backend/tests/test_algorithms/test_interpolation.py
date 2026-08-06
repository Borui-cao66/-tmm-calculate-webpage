"""光谱插值工具测试。"""

from __future__ import annotations

import numpy as np
import pytest

from app.algorithms.interpolation import (
    estimate_n_from_k,
    interpolate_nk,
    make_wavelength_grid,
)


def test_grid_shape_and_bounds() -> None:
    grid = make_wavelength_grid(300.0, 25000.0, 300)
    assert grid.shape == (300,)
    assert grid[0] == pytest.approx(300.0)
    assert grid[-1] == pytest.approx(25000.0)
    assert np.all(np.diff(grid) > 0)


def test_grid_linear_default() -> None:
    grid = make_wavelength_grid(300.0, 1300.0, 5)
    assert grid[0] == pytest.approx(300.0)
    assert grid[1] == pytest.approx(550.0)
    assert grid[2] == pytest.approx(800.0)
    assert grid[-1] == pytest.approx(1300.0)


def test_grid_log_uniform() -> None:
    grid = make_wavelength_grid(300.0, 25000.0, 300, grid_type="log")
    log_spacing = np.diff(np.log10(grid))
    assert np.allclose(log_spacing, log_spacing[0])


def test_grid_unknown_type_raises() -> None:
    with pytest.raises(ValueError):
        make_wavelength_grid(300.0, 1000.0, 10, grid_type="sqrt")


def test_grid_invalid_range() -> None:
    with pytest.raises(ValueError):
        make_wavelength_grid(0.0, 100.0)
    with pytest.raises(ValueError):
        make_wavelength_grid(100.0, 50.0)


def test_interpolate_constant_material() -> None:
    grid = make_wavelength_grid(300.0, 25000.0, 100)
    wl = np.array([400.0, 800.0, 1200.0])
    n, k = interpolate_nk(
        grid, wl, np.array([1.5, 1.5, 1.5]), np.array([0.01, 0.01, 0.01])
    )
    assert np.allclose(n, 1.5)
    assert np.allclose(k, 0.01)


def test_interpolate_linear_trend() -> None:
    # 51 点线性网格使 1000nm 恰为网格点，便于精确断言
    grid = make_wavelength_grid(500.0, 1500.0, 51)
    wl = np.array([500.0, 1000.0, 1500.0])
    n_data = np.array([1.6, 1.5, 1.4])
    k_data = np.array([0.0, 0.05, 0.1])
    n, k = interpolate_nk(grid, wl, n_data, k_data)
    mid = int(np.argmin(np.abs(grid - 1000.0)))
    # k 为线性插值，数据点上应精确；n 为 log-log 插值，仅断言落在区间内
    assert k[mid] == pytest.approx(0.05, abs=1e-9)
    assert n_data[2] < n[mid] < n_data[0]
    assert n[0] > n[-1]
    assert k[0] < k[-1]


def test_interpolate_extrapolation_clamps_to_endpoint() -> None:
    grid = make_wavelength_grid(200.0, 3000.0, 50)
    wl = np.array([400.0, 800.0])
    n_data = np.array([1.5, 1.6])
    k_data = np.array([0.01, 0.02])
    n, k = interpolate_nk(grid, wl, n_data, k_data)
    assert n[0] == pytest.approx(n_data[0])
    assert k[-1] == pytest.approx(k_data[-1])


def test_interpolate_length_mismatch() -> None:
    grid = make_wavelength_grid(300.0, 1000.0, 10)
    with pytest.raises(ValueError):
        interpolate_nk(grid, np.array([400.0, 500.0]), np.array([1.5]), np.array([0.0, 0.0]))


def test_interpolate_too_few_points() -> None:
    grid = make_wavelength_grid(300.0, 1000.0, 10)
    with pytest.raises(ValueError):
        interpolate_nk(grid, np.array([400.0]), np.array([1.5]), np.array([0.0]))


def test_estimate_n_from_k_zero_k_gives_one() -> None:
    wl = np.array([400.0, 500.0, 600.0, 700.0, 800.0])
    k = np.zeros(5)
    n = estimate_n_from_k(wl, k)
    assert np.allclose(n, 1.0)


def test_estimate_n_from_k_trend() -> None:
    """k 峰位于中间波长时，长波侧折射率高于短波侧。"""
    wl = np.array([400.0, 500.0, 600.0, 700.0, 800.0])
    k = np.array([0.0, 0.1, 0.2, 0.1, 0.0])
    n = estimate_n_from_k(wl, k)
    assert n.shape == wl.shape
    assert np.all(np.isfinite(n))
    assert n[-1] > n[0]
    assert n[-1] > 1.0


def test_estimate_n_from_k_validation() -> None:
    with pytest.raises(ValueError):
        estimate_n_from_k(np.array([400.0, 500.0]), np.array([0.1, 0.2]))
    with pytest.raises(ValueError):
        estimate_n_from_k(np.array([400.0, 500.0, 0.0]), np.array([0.1, 0.2, 0.3]))
