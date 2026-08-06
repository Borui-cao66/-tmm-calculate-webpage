"""光合有效辐射（PAR）与 McCree RQE 加权透过率。

RQE（相对量子效率）曲线数据取 McCree (1972) 标准曲线，400~700nm
每 25nm 一点，软件内线性插值。M5 作物匹配模块复用本模块数据。

数据来源：McCree, K. J. (1972). "The action spectrum, absorptance and
quantum yield of photosynthesis in crop plants." Agricultural Meteorology
9: 191-216.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from numpy.typing import NDArray

# numpy 2.0 将 trapz 更名为 trapezoid
_trapz = getattr(np, "trapezoid", None) or np.trapz  # type: ignore[attr-defined]

PAR_MIN_NM = 400.0  # PAR 段下限（nm）
PAR_MAX_NM = 700.0  # PAR 段上限（nm）

# McCree RQE 曲线离散点（波长 nm, 相对量子效率）；峰值 ~620nm 归一化为 1.0
RQE_POINTS: list[tuple[float, float]] = [
    (400.0, 0.23),
    (425.0, 0.30),
    (450.0, 0.55),
    (475.0, 0.75),
    (500.0, 0.84),
    (525.0, 0.88),
    (550.0, 0.90),
    (575.0, 0.92),
    (600.0, 0.96),
    (625.0, 1.00),
    (650.0, 0.96),
    (675.0, 0.85),
    (700.0, 0.58),
]

RQE_SOURCE = "McCree, K. J. (1972), Agricultural Meteorology 9:191-216"


def _rqe_grid() -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    wl = np.array([p[0] for p in RQE_POINTS], dtype=np.float64)
    rqe = np.array([p[1] for p in RQE_POINTS], dtype=np.float64)
    return wl, rqe


def mccree_rqe(wavelength_nm: float) -> float:
    """按波长线性插值 McCree RQE；越界时钳制到端点值。"""
    wl, rqe = _rqe_grid()
    return float(np.interp(wavelength_nm, wl, rqe))


def rqe_integral(min_nm: float = PAR_MIN_NM, max_nm: float = PAR_MAX_NM) -> float:
    """McCree RQE 在 [min_nm, max_nm] 上的积分（插值网格梯形积分）。

    作为光谱匹配加权归一化分母（T5.2 验收：积分有限且为正）。
    """
    if not (PAR_MIN_NM <= min_nm < max_nm <= PAR_MAX_NM):
        raise ValueError("积分区间须位于 PAR 波段内且 min < max")
    grid = np.linspace(min_nm, max_nm, 401)
    rqe = np.array([mccree_rqe(float(x)) for x in grid], dtype=np.float64)
    return float(_trapz(rqe, grid))


def par_weighted_transmittance(
    wavelengths_nm: NDArray[np.float64], transmittance: NDArray[np.float64]
) -> tuple[float, float]:
    """PAR 段透过率指标。

    - T_PAR：简单平均透过率（400~700nm 网格点均值）
    - T_PAR_w：McCree RQE 加权透过率 ∫RQE·T dλ / ∫RQE dλ（梯形积分）

    返回 (T_PAR, T_PAR_w)。
    """
    wl = np.asarray(wavelengths_nm, dtype=np.float64)
    tr = np.asarray(transmittance, dtype=np.float64)
    if wl.shape != tr.shape or wl.size < 2:
        raise ValueError("波长与透过率数组长度不一致或点数不足")
    mask = (wl >= PAR_MIN_NM) & (wl <= PAR_MAX_NM)
    if int(mask.sum()) < 2:
        raise ValueError("PAR 段内采样点不足，无法计算指标")
    wl_par = wl[mask]
    tr_par = tr[mask]
    t_par = float(np.mean(tr_par))
    rqe = np.array([mccree_rqe(float(x)) for x in wl_par], dtype=np.float64)
    t_par_w = float(_trapz(tr_par * rqe, wl_par) / _trapz(rqe, wl_par))
    return t_par, t_par_w
