"""多层薄膜光学传输矩阵算法（TMM）。

支持垂直入射与斜入射（TE/s、TM/p 偏振），通用复导纳法实现。
返回 (R, T, A)，其中 A = 1 - R - T。
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from numpy.typing import NDArray

# 能量守恒容差默认值（0.5%），与 config.DEFAULT_ENERGY_TOL 保持一致
STABILITY_TOL_DEFAULT = 0.005


def stability_check(
    r_value: float,
    t_value: float,
    a_value: float,
    tol: float = STABILITY_TOL_DEFAULT,
) -> tuple[bool, str]:
    """稳定性自检：结果有限、0≤R,T,A、|R+T+A−1|≤tol。

    供计算编排按波长调用：任一违反即标记该波长不稳定（触发降级链）。
    返回 (是否稳定, 原因)；稳定时原因为空字符串。

    参数：
        r_value / t_value / a_value: 反射率/透射率/吸收率
        tol: 能量守恒容差（默认 0.005，即 0.5%）
    """
    values = (r_value, t_value, a_value)
    if not all(np.isfinite(v) for v in values):
        return False, "结果包含非有限值（NaN/Inf）"
    if r_value < -1e-9 or t_value < -1e-9 or a_value < -1e-9:
        return False, "R/T/A 出现负值，物理不合法"
    if abs(r_value + t_value + a_value - 1.0) > tol:
        deviation = abs(r_value + t_value + a_value - 1.0)
        return False, f"能量守恒偏差 {deviation:.3e} 超过容差 {tol:.3e}"
    return True, ""


def _interface_matrix(eta_a: complex, eta_b: complex) -> NDArray[np.complex128]:
    """界面传输矩阵 M_ab（导纳表示）。"""
    denom = 2.0 * eta_a
    s = eta_a + eta_b
    d = eta_a - eta_b
    return np.array([[s / denom, d / denom], [d / denom, s / denom]])


def _propagation_matrix(phase: complex) -> NDArray[np.complex128]:
    """层内传播矩阵 P(δ)。"""
    p = np.exp(1j * phase)
    return np.array([[p, 0.0], [0.0, 1.0 / p]])


def validate_rt_inputs(
    n_list: list[complex],
    thickness_nm: list[float],
    wavelength_nm: float,
    angle_deg: float,
    polarization: str,
) -> None:
    """TMM / S-matrix / 无干涉近似共用的入参校验。"""
    if len(n_list) != len(thickness_nm):
        raise ValueError("n_list 与 thickness_nm 长度必须一致")
    if wavelength_nm <= 0:
        raise ValueError("波长必须为正")
    if not 0.0 <= angle_deg <= 90.0:
        raise ValueError("入射角必须在 0~90° 之间")
    if polarization not in ("s", "p"):
        raise ValueError("polarization 仅支持 s/p")


def admittances(
    n_list: list[complex],
    n0: float = 1.0,
    n_out: float = 1.5,
    angle_deg: float = 0.0,
    polarization: str = "s",
) -> tuple[complex, list[complex], complex]:
    """计算入射介质/各层/出射介质的复导纳序列。

    导纳约定（与偏振相关）：
        s（TE）：eta = n·cosθ
        p（TM）：eta = n / cosθ
    cosθ 由 Snell 定律求出（复折射率下为复数）。
    返回 (eta0, layer_etas, eta_out)。
    """
    sin0 = n0 * np.sin(np.radians(angle_deg))

    def cos_theta(n: complex) -> complex:
        if angle_deg == 0.0:
            return 1.0 + 0.0j
        sin_i = sin0 / n
        return complex(np.sqrt(1.0 - sin_i**2))

    def admittance(n: complex, cos_t: complex) -> complex:
        if polarization == "s":
            return n * cos_t
        return n / cos_t

    eta0 = admittance(complex(n0), cos_theta(complex(n0)))
    eta_out = admittance(complex(n_out), cos_theta(complex(n_out)))
    layer_etas = [admittance(n, cos_theta(n)) for n in n_list]
    return eta0, layer_etas, eta_out


def propagation_phase(
    n: complex,
    thickness_nm: float,
    wavelength_nm: float,
    angle_deg: float = 0.0,
    n0: float = 1.0,
) -> complex:
    """层内传播相位 δ = 2π·n·cosθ·d/λ（正向传播因子 e^{-iδ} 中的 δ）。"""
    sin0 = n0 * np.sin(np.radians(angle_deg))
    if angle_deg == 0.0:
        cos_t = 1.0 + 0.0j
    else:
        sin_i = sin0 / n
        cos_t = complex(np.sqrt(1.0 - sin_i**2))
    return 2.0 * np.pi * n * cos_t * thickness_nm / wavelength_nm


def tmm_rt(
    n_list: list[complex],
    thickness_nm: list[float],
    wavelength_nm: float,
    n0: float = 1.0,
    n_out: float = 1.5,
    angle_deg: float = 0.0,
    polarization: str = "s",
) -> tuple[float, float, float]:
    """计算多层膜在给定波长下的反射率/透射率/吸收率。

    参数：
        n_list: 各层复折射率 ñ = n + ik（不含入射/出射介质）
        thickness_nm: 各层厚度（nm）
        wavelength_nm: 波长（nm）
        n0: 入射介质折射率（默认空气 1.0）
        n_out: 出射介质折射率（默认 1.5，可配置）
        angle_deg: 入射角（度，0~90）
        polarization: "s"（TE）或 "p"（TM）；垂直入射时两者等价

    返回 (R, T, A)；A 由能量守恒补差得到。
    """
    validate_rt_inputs(n_list, thickness_nm, wavelength_nm, angle_deg, polarization)
    eta0, layer_etas, eta_out = admittances(n_list, n0, n_out, angle_deg, polarization)
    all_etas = [eta0, *layer_etas, eta_out]

    if not n_list:
        matrix = _interface_matrix(eta0, eta_out)
    else:
        matrix = _interface_matrix(all_etas[0], all_etas[1])
        for i, thickness in enumerate(thickness_nm):
            # 总矩阵按 E_0 = M_total · E_out 构造（回溯方向）：
            # 正向传播相位 e^{-iδ} 对应吸收衰减，故此处取负相位。
            phase = -propagation_phase(
                n_list[i], thickness, wavelength_nm, angle_deg, n0
            )
            matrix = matrix @ _propagation_matrix(phase)
            matrix = matrix @ _interface_matrix(all_etas[i + 1], all_etas[i + 2])

    r = matrix[1, 0] / matrix[0, 0]
    t = 1.0 / matrix[0, 0]
    r_value = abs(r) ** 2
    power_ratio = (eta_out / eta0).real
    t_value = power_ratio * abs(t) ** 2
    if t_value < 0.0:
        t_value = 0.0
    a_value = 1.0 - r_value - t_value
    return float(r_value), float(t_value), float(a_value)
