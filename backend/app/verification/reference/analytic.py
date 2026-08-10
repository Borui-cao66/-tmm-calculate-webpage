"""V2 解析基准：Fresnel 公式族（test.md §3.1）。

独立实现，不调用业务算法（tmm.py / smatrix.py），避免同源错误：
- fresnel_interface：单界面振幅系数（含斜入射 s/p）
- fresnel_single_layer：单层膜公式
- fresnel_multilayer：多层特征矩阵法（Characteristic matrix）
- analytic_spectrum：对轨 A 可解算例在网格上逐点计算；数据库材料
  算例 / 强吸收厚层（C7）无解析解，返回 None。

导纳约定与业务算法一致：s（TE）η=n·cosθ；p（TM）η=n/cosθ。
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from app.verification.common import SpectrumResult

if TYPE_CHECKING:
    from numpy.typing import NDArray

    from app.verification.cases.model import BenchmarkCase


def _cos_theta(n: complex, n0: float, angle_deg: float) -> complex:
    """层内 cosθ（Snell 定律，复折射率下为复数）。"""
    if angle_deg == 0.0:
        return 1.0 + 0.0j
    sin0 = n0 * np.sin(np.radians(angle_deg))
    return complex(np.sqrt(1.0 - (sin0 / n) ** 2))


def _eta(n: complex, cos_t: complex, polarization: str) -> complex:
    """光学导纳（s/p 偏振约定）。"""
    if polarization == "s":
        return n * cos_t
    return n / cos_t


def _eta_for(
    n: complex,
    n0: float,
    angle_deg: float,
    polarization: str,
) -> complex:
    """由复折射率直接算导纳。"""
    return _eta(n, _cos_theta(n, n0, angle_deg), polarization)


def fresnel_interface(
    n0: float,
    n1: complex,
    polarization: str = "s",
    angle_deg: float = 0.0,
) -> tuple[complex, complex]:
    """单界面振幅反射/透射系数 (r, t)。"""
    eta0 = _eta_for(complex(n0), float(n0), angle_deg, polarization)
    eta1 = _eta_for(n1, float(n0), angle_deg, polarization)
    s = eta0 + eta1
    return (eta0 - eta1) / s, 2.0 * eta0 / s


def fresnel_single_layer(
    n0: float,
    n1: complex,
    n2: float,
    d_nm: float,
    wavelength_nm: float,
    polarization: str = "s",
    angle_deg: float = 0.0,
) -> tuple[float, float, float]:
    """单层膜解析公式，返回 (R, T, A)。

    r = (r01 + r12·e^{2iδ}) / (1 + r01·r12·e^{2iδ})
    t = t01·t12·e^{iδ} / (1 + r01·r12·e^{2iδ})，δ = 2π·n1·cosθ·d/λ
    """
    r01, t01 = fresnel_interface(n0, n1, polarization, angle_deg)
    # n1 可能是吸收介质，界面 n1→n2 的入射侧折射率应取 n1（复数）
    r12c, t12c = _interface_from_to(n1, complex(n2), n0, angle_deg, polarization)

    delta = 2.0 * np.pi * n1 * _cos_theta(n1, n0, angle_deg) * d_nm / wavelength_nm
    phase2 = np.exp(2j * delta)
    r = (r01 + r12c * phase2) / (1.0 + r01 * r12c * phase2)
    t = t01 * t12c * np.exp(1j * delta) / (1.0 + r01 * r12c * phase2)

    eta0 = _eta_for(complex(n0), n0, angle_deg, polarization)
    eta_out = _eta_for(complex(n2), n0, angle_deg, polarization)
    r_value = float(abs(r) ** 2)
    t_value = float((eta_out / eta0).real * abs(t) ** 2)
    if t_value < 0.0:
        t_value = 0.0
    return r_value, t_value, 1.0 - r_value - t_value


def _interface_from_to(
    n_left: complex,
    n_right: complex,
    n0: float,
    angle_deg: float,
    polarization: str,
) -> tuple[complex, complex]:
    """任意两侧折射率的界面振幅系数（辅助函数，避免重复实现）。"""
    eta_left = _eta_for(n_left, n0, angle_deg, polarization)
    eta_right = _eta_for(n_right, n0, angle_deg, polarization)
    s = eta_left + eta_right
    return (eta_left - eta_right) / s, 2.0 * eta_left / s


def fresnel_multilayer(
    n_list: list[complex],
    d_list: list[float],
    n0: float,
    n_out: float,
    wavelength_nm: float,
    polarization: str = "s",
    angle_deg: float = 0.0,
) -> tuple[float, float, float]:
    """多层特征矩阵法，返回 (R, T, A)。

    每层特征矩阵 M_i = [[cosδ, i·sinδ/η], [i·η·sinδ, cosδ]]；
    总矩阵 M = M_1·M_2·…·M_n；
    [B] = M·[1, η_out]^T；r = (η0·B − C)/(η0·B + C)；t = 2η0/(η0·B + C)。
    """
    if len(n_list) != len(d_list):
        raise ValueError("n_list 与 d_list 长度必须一致")
    eta0 = _eta_for(complex(n0), n0, angle_deg, polarization)
    eta_out = _eta_for(complex(n_out), n0, angle_deg, polarization)

    matrix = np.eye(2, dtype=np.complex128)
    for n, d in zip(n_list, d_list, strict=True):
        cos_t = _cos_theta(n, n0, angle_deg)
        eta = _eta(n, cos_t, polarization)
        delta = 2.0 * np.pi * n * cos_t * d / wavelength_nm
        layer = np.array(
            [
                [np.cos(delta), 1j * np.sin(delta) / eta],
                [1j * eta * np.sin(delta), np.cos(delta)],
            ],
            dtype=np.complex128,
        )
        matrix = matrix @ layer

    b_vec = matrix @ np.array([1.0 + 0.0j, eta_out])
    b, c = complex(b_vec[0]), complex(b_vec[1])
    r = (eta0 * b - c) / (eta0 * b + c)
    t = 2.0 * eta0 / (eta0 * b + c)

    r_value = float(abs(r) ** 2)
    t_value = float((eta_out / eta0).real * abs(t) ** 2)
    if t_value < 0.0:
        t_value = 0.0
    return r_value, t_value, 1.0 - r_value - t_value


def _is_analytic_solvable(case: BenchmarkCase) -> bool:
    """轨 A 可解判断：非常数层（数据库材料）或期望降级算例无解析解。"""
    if case.expect_degrade:
        return False
    return all(layer.material_name is None for layer in case.layers)


def analytic_spectrum(
    case: BenchmarkCase,
    grid: NDArray[np.float64],
) -> SpectrumResult | None:
    """对轨 A 可解算例在网格上逐点计算解析光谱。

    数据库材料算例（C4/C5）与强吸收厚层（C7）无解析解，返回 None。
    """
    if not _is_analytic_solvable(case):
        return None
    cfg = case.config
    n_list: list[complex] = []
    d_list: list[float] = []
    for layer in case.layers:
        assert layer.n is not None  # _is_analytic_solvable 已保证非常数层
        n_list.append(complex(layer.n.real, layer.n.imag))
        d_list.append(layer.thickness_nm)

    r_vals: list[float] = []
    t_vals: list[float] = []
    a_vals: list[float] = []
    for wl in grid:
        if not n_list:
            r, t, a = fresnel_multilayer(
                [], [], cfg.n0, cfg.n_out, float(wl), cfg.polarization, cfg.angle_deg
            )
        elif len(n_list) == 1:
            r, t, a = fresnel_single_layer(
                cfg.n0, n_list[0], cfg.n_out, d_list[0], float(wl),
                cfg.polarization, cfg.angle_deg,
            )
        else:
            r, t, a = fresnel_multilayer(
                n_list, d_list, cfg.n0, cfg.n_out, float(wl),
                cfg.polarization, cfg.angle_deg,
            )
        r_vals.append(r)
        t_vals.append(t)
        a_vals.append(a)
    return SpectrumResult(
        wavelengths_nm=tuple(float(x) for x in grid),
        transmittance=tuple(t_vals),
        reflectance=tuple(r_vals),
        absorptance=tuple(a_vals),
    )
