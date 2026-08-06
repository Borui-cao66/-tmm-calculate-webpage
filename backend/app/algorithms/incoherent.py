"""无干涉近似兜底算法。

物理前提：干涉效应可忽略（强吸收、厚层等场景），各层功率独立组合。
每层视为独立单元：界面功率反射/透射由 Fresnel 导纳公式给出，层内
单程强度衰减 e^{-2·Im(δ)}（δ = 2π·n·cosθ·d/λ），自下而上按多次
反射（功率，无相位）递归组合。

约定与 tmm.py / smatrix.py 完全一致；签名与 tmm_rt 相同。
"""

from __future__ import annotations

import numpy as np

from app.algorithms.tmm import admittances, propagation_phase, validate_rt_inputs


def _interface_power_reflectance(eta_a: complex, eta_b: complex) -> float:
    """界面（a→b）功率反射率 |r|²。"""
    r = (eta_a - eta_b) / (eta_a + eta_b)
    return float(abs(r) ** 2)


def incoherent_rt(
    n_list: list[complex],
    thickness_nm: list[float],
    wavelength_nm: float,
    n0: float = 1.0,
    n_out: float = 1.5,
    angle_deg: float = 0.0,
    polarization: str = "s",
) -> tuple[float, float, float]:
    """无干涉功率组合计算多层膜 R/T/A。

    返回 (R, T, A)，A = 1 - R - T。
    """
    validate_rt_inputs(n_list, thickness_nm, wavelength_nm, angle_deg, polarization)
    eta0, layer_etas, eta_out = admittances(n_list, n0, n_out, angle_deg, polarization)
    all_etas = [eta0, *layer_etas, eta_out]

    if not n_list:
        r_value = _interface_power_reflectance(eta0, eta_out)
        t_value = 1.0 - r_value
        return float(r_value), float(t_value), 0.0

    # 自下而上（出口侧）递归组合各层与界面
    r_below = _interface_power_reflectance(all_etas[-2], all_etas[-1])
    t_below = 1.0 - r_below
    for i in range(len(n_list) - 1, -1, -1):
        delta = propagation_phase(
            n_list[i], thickness_nm[i], wavelength_nm, angle_deg, n0
        )
        single = float(np.exp(-2.0 * delta.imag))  # 单程强度衰减
        double = single * single  # 往返双程
        r_front = _interface_power_reflectance(all_etas[i], all_etas[i + 1])
        t_front = 1.0 - r_front
        denom = 1.0 - r_front * r_below * double
        r_below = r_front + t_front * t_front * double * r_below / denom
        t_below = t_front * single * t_below / denom

    a_value = 1.0 - r_below - t_below
    return float(r_below), float(t_below), float(a_value)
