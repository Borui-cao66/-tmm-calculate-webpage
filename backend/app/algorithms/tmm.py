"""TMM 公共工具：入参校验与稳定性自检。

本模块仅保留运行时使用的辅助函数（stability_check / validate_rt_inputs）。
原旧版 TMM 算法（tmm_rt 及其配套矩阵函数 admittances / propagation_phase /
_interface_matrix / _propagation_matrix）与 smatrix.py / incoherent.py 已随
算法迁移至 tmm_reference（tmm v0.2.0 vendored）而删除。
"""

from __future__ import annotations

import numpy as np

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


def validate_rt_inputs(
    n_list: list[complex],
    thickness_nm: list[float],
    wavelength_nm: float,
    angle_deg: float,
    polarization: str,
) -> None:
    """计算入参校验（原 TMM / S-matrix / 无干涉近似共用）。"""
    if len(n_list) != len(thickness_nm):
        raise ValueError("n_list 与 thickness_nm 长度必须一致")
    if wavelength_nm <= 0:
        raise ValueError("波长必须为正")
    if not 0.0 <= angle_deg <= 90.0:
        raise ValueError("入射角必须在 0~90° 之间")
    if polarization not in ("s", "p"):
        raise ValueError("polarization 仅支持 s/p")
