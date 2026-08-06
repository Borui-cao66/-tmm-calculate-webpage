"""S-matrix（散射矩阵）兜底算法。

采用 Redheffer 星积逐层组合界面与均匀层的 S 矩阵，数值上比传输矩阵
（TMM）更稳定：组合过程中只出现单位模/衰减因子，避免 TMM 总矩阵中
吸收层 e^{+k·d} 增涨项与干涉项之间的灾难性抵消。

振幅约定与相位符号与 tmm.py 完全一致（e^{-iωt} 时域约定）：
- 层内传播相位 δ = 2π·n·cosθ·d/λ，正向传播因子 e^{-iδ}（吸收衰减）。
- 出射功率需乘 (eta_out/eta0) 的实部。

S 矩阵定义（L=左侧、R=右侧，+ 为向右传播，- 为向左传播）：
    [E_L^-]   [S11  S12] [E_L^+]
    [E_R^+] = [S21  S22] [E_R^-]
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from app.algorithms.tmm import admittances, propagation_phase, validate_rt_inputs

if TYPE_CHECKING:
    from numpy.typing import NDArray


def _interface_smatrix(eta_a: complex, eta_b: complex) -> NDArray[np.complex128]:
    """单界面（a→b）振幅 S 矩阵。"""
    s = eta_a + eta_b
    r_ab = (eta_a - eta_b) / s
    r_ba = -r_ab
    t_ab = 2.0 * eta_a / s
    t_ba = 2.0 * eta_b / s
    return np.array([[r_ab, t_ba], [t_ab, r_ba]], dtype=np.complex128)


def _layer_smatrix(phase: complex) -> NDArray[np.complex128]:
    """厚度为 d 的均匀层 S 矩阵（相位 δ=2π·n·cosθ·d/λ）。

    正向传播因子 e^{+iδ}：吸收介质中 |e^{iδ}|<1（衰减），纯相位介质中模=1。
    """
    p = np.exp(1j * phase)
    return np.array([[0.0, p], [p, 0.0]], dtype=np.complex128)


def _star_product(
    sa: NDArray[np.complex128], sb: NDArray[np.complex128]
) -> NDArray[np.complex128]:
    """Redheffer 星积：S = SA ⊛ SB（元素均为标量，顺序无关）。"""
    s11a, s12a, s21a, s22a = sa[0, 0], sa[0, 1], sa[1, 0], sa[1, 1]
    s11b, s12b, s21b, s22b = sb[0, 0], sb[0, 1], sb[1, 0], sb[1, 1]
    denom = 1.0 - s22a * s11b
    s11 = s11a + s12a * s11b * s21a / denom
    s12 = s12a * s12b / denom
    s21 = s21b * s21a / denom
    s22 = s22b + s21b * s22a * s12b / denom
    return np.array([[s11, s12], [s21, s22]], dtype=np.complex128)


def smatrix_rt(
    n_list: list[complex],
    thickness_nm: list[float],
    wavelength_nm: float,
    n0: float = 1.0,
    n_out: float = 1.5,
    angle_deg: float = 0.0,
    polarization: str = "s",
) -> tuple[float, float, float]:
    """S-matrix 计算多层膜反射率/透射率/吸收率。

    签名与返回约定与 tmm_rt 完全一致：返回 (R, T, A)，A = 1 - R - T。
    """
    validate_rt_inputs(n_list, thickness_nm, wavelength_nm, angle_deg, polarization)
    eta0, layer_etas, eta_out = admittances(n_list, n0, n_out, angle_deg, polarization)
    all_etas = [eta0, *layer_etas, eta_out]

    if not n_list:
        smatrix = _interface_smatrix(eta0, eta_out)
    else:
        smatrix = _interface_smatrix(all_etas[0], all_etas[1])
        for i, thickness in enumerate(thickness_nm):
            phase = propagation_phase(
                n_list[i], thickness, wavelength_nm, angle_deg, n0
            )
            smatrix = _star_product(smatrix, _layer_smatrix(phase))
            smatrix = _star_product(
                smatrix, _interface_smatrix(all_etas[i + 1], all_etas[i + 2])
            )

    r_value = abs(smatrix[0, 0]) ** 2
    power_ratio = (eta_out / eta0).real
    t_value = power_ratio * abs(smatrix[1, 0]) ** 2
    if t_value < 0.0:
        t_value = 0.0
    a_value = 1.0 - r_value - t_value
    return float(r_value), float(t_value), float(a_value)
