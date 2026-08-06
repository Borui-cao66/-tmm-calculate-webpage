"""光谱插值工具：波长网格生成、n/k 插值、Kramers-Kronig 估算。

约定：所有波长单位均为 nm。
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from numpy.typing import NDArray

# numpy 2.0 将 trapz 更名为 trapezoid
_trapz = getattr(np, "trapezoid", None) or np.trapz  # type: ignore[attr-defined]

_SPEED_OF_LIGHT_MS = 299792458.0  # m/s


def make_wavelength_grid(
    min_nm: float = 300.0,
    max_nm: float = 25000.0,
    points: int = 300,
    grid_type: str = "linear",
) -> NDArray[np.float64]:
    """生成波长网格。

    - linear：线性均匀（默认，与任务文档一致）；
    - log：对数均匀，适合短波段光谱变化快的宽波段展示。

    光谱响应在短波段变化快，对数网格在宽波段（300~25000 nm）上更合理。
    """
    if min_nm <= 0 or max_nm <= min_nm:
        raise ValueError("波长范围非法: 需要 0 < min_nm < max_nm")
    if points < 2:
        raise ValueError("采样点数至少为 2")
    if grid_type == "linear":
        return np.linspace(min_nm, max_nm, points)
    if grid_type == "log":
        return np.logspace(np.log10(min_nm), np.log10(max_nm), points)
    raise ValueError(f"未知网格类型: {grid_type}（仅支持 linear/log）")


def interpolate_nk(
    wl_grid: NDArray[np.float64],
    wl_data: NDArray[np.float64],
    n_data: NDArray[np.float64],
    k_data: NDArray[np.float64],
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """对材料光学常数做波长插值。

    - n 采用对数-对数插值（折射率在宽波段近似幂律/对数线性）；
    - k 采用线性插值；
    - 超出数据范围的波长使用最近端点值外推。

    数据按波长升序排序后插值。
    """
    if wl_data.shape[0] != n_data.shape[0] or wl_data.shape[0] != k_data.shape[0]:
        raise ValueError("光学常数数组长度必须与波长数组一致")
    if wl_data.shape[0] < 2:
        raise ValueError("光学常数至少需要 2 个波长点")

    order = np.argsort(wl_data)
    wl_sorted = wl_data[order]
    n_sorted = n_data[order]
    k_sorted = k_data[order]

    if np.any(n_sorted <= 0):
        raise ValueError("折射率必须为正")

    n_interp = np.exp(
        np.interp(np.log(wl_grid), np.log(wl_sorted), np.log(n_sorted))
    )
    k_interp = np.interp(wl_grid, wl_sorted, k_sorted)
    return n_interp, k_interp


def estimate_n_from_k(
    wl_nm: NDArray[np.float64], k: NDArray[np.float64]
) -> NDArray[np.float64]:
    """由消光系数 k 经 Kramers-Kronig 变换估算折射率 n。

    实现：n(ω) = 1 + (2/π) · P ∫₀^∞ ω' k(ω') / (ω'² − ω²) dω'，
    对离散频率网格用梯形积分逼近主值积分（剔除奇点）。

    该估算仅用于缺少 n 数据时的工程近似。
    """
    if wl_nm.shape != k.shape:
        raise ValueError("波长与消光系数数组长度必须一致")
    if wl_nm.shape[0] < 3:
        raise ValueError("KK 变换至少需要 3 个波长点")
    if np.any(wl_nm <= 0):
        raise ValueError("波长必须为正")

    omega = 2.0 * np.pi * _SPEED_OF_LIGHT_MS / (wl_nm * 1e-9)
    # 角频率升序排序后积分，避免梯形积分方向带来的符号错误
    order = np.argsort(omega)
    omega_sorted = omega[order]
    k_sorted = k[order]
    n_sorted = np.ones_like(omega_sorted)
    for i, w in enumerate(omega_sorted):
        mask = np.ones(omega_sorted.shape[0], dtype=bool)
        mask[i] = False
        integrand = omega_sorted[mask] * k_sorted[mask] / (omega_sorted[mask] ** 2 - w**2)
        n_sorted[i] = 1.0 + (2.0 / np.pi) * float(_trapz(integrand, omega_sorted[mask]))
    n = np.empty_like(n_sorted)
    n[order] = n_sorted
    return n
