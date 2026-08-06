"""长波发射率/吸收率计算（基尔霍夫定律）。

发射率 ε = ∫ A(λ)B(λ,T)dλ / ∫ B(λ,T)dλ（长波段内，梯形积分）；
吸收率 α = ε（基尔霍夫定律，同一物体在同一温度下）。
B(λ,T) 为普朗克黑体光谱辐射亮度，波长输入 nm、内部换算为米。
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from numpy.typing import NDArray

# numpy 2.0 将 trapz 更名为 trapezoid
_trapz = getattr(np, "trapezoid", None) or np.trapz  # type: ignore[attr-defined]

# CODATA 常量
_PLANCK_J_S = 6.62607015e-34  # h (J·s)
_SPEED_OF_LIGHT_MS = 299792458.0  # c (m/s)
_BOLTZMANN_J_K = 1.380649e-23  # k_B (J/K)


def planck_spectral_radiance(
    wavelength_nm: NDArray[np.float64] | float, temp_k: float
) -> NDArray[np.float64] | float:
    """普朗克黑体光谱辐射亮度 B_λ(T)（W·m⁻³·sr⁻¹）。

    参数：
        wavelength_nm: 波长（nm，标量或数组）
        temp_k: 黑体温度（K）
    """
    if temp_k <= 0:
        raise ValueError("黑体温度必须为正")
    lam = np.asarray(wavelength_nm, dtype=np.float64) * 1e-9  # nm -> m
    exp_arg = (_PLANCK_J_S * _SPEED_OF_LIGHT_MS) / (lam * _BOLTZMANN_J_K * temp_k)
    with np.errstate(over="ignore", divide="ignore"):
        radiance = (2.0 * _PLANCK_J_S * _SPEED_OF_LIGHT_MS**2 / lam**5) / np.expm1(
            exp_arg
        )
    return radiance if isinstance(wavelength_nm, np.ndarray) else float(radiance)


def emissivity(
    wavelengths_nm: NDArray[np.float64],
    absorption: NDArray[np.float64],
    temp_k: float,
    band_min_nm: float,
    band_max_nm: float,
) -> tuple[float, float]:
    """长波发射率/吸收率。

    ε = Σ A(λ)B(λ,T)Δλ / Σ B(λ,T)Δλ（长波段内梯形积分）；α = ε。

    参数：
        wavelengths_nm: 波长数组（nm）
        absorption: 对应吸收率数组 A(λ)
        temp_k: 黑体温度（K）
        band_min_nm / band_max_nm: 长波波段范围（nm）

    返回 (ε, α)。
    """
    if temp_k <= 0:
        raise ValueError("黑体温度必须为正")
    if band_min_nm >= band_max_nm:
        raise ValueError("长波波段范围非法: 需要 min < max")
    wl = np.asarray(wavelengths_nm, dtype=np.float64)
    ab = np.asarray(absorption, dtype=np.float64)
    if wl.shape != ab.shape or wl.size < 2:
        raise ValueError("波长与吸收率数组长度不一致或点数不足")
    mask = (wl >= band_min_nm) & (wl <= band_max_nm)
    if int(mask.sum()) < 2:
        raise ValueError("长波波段内采样点不足，无法积分")
    wl_band = wl[mask]
    ab_band = ab[mask]
    b = np.asarray(planck_spectral_radiance(wl_band, temp_k), dtype=np.float64)
    numerator = float(_trapz(ab_band * b, wl_band))
    denominator = float(_trapz(b, wl_band))
    if denominator <= 0:
        raise ValueError("黑体权重积分非正，无法计算发射率")
    eps = numerator / denominator
    return min(max(eps, 0.0), 1.0), min(max(eps, 0.0), 1.0)
