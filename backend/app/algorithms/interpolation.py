"""光谱插值工具：波长网格生成、n/k 插值。

约定：所有波长单位均为 nm。
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from numpy.typing import NDArray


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
