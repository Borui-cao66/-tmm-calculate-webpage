"""V3 参考基准：Python tmm 库适配（test.md §3.2，轨 B）。

tmm 0.2.0 约定：
- coh_tmm(pol, n_list, d_list, th_0, lam_vac)，n_list/d_list 等长，
  d_list 首尾必须为 inf（入射/出射半无限介质）；
- n_list[0] 为入射介质折射率，n_list[-1] 为出射介质折射率（可自定义）；
- 吸收率 A = 1 − R − T（tmm 库按能量守恒补差）。

tmm 为可选依赖：未安装时 available() 返回 False，spectrum() 抛
ReferenceUnavailable，runner 捕获后在报告中标注。

相干性判定与线上管线保持一致（app.algorithms.optical_pipeline.decide_coherency）：
存在非相干层时改用 tmm.inc_tmm 部分相干计算，保证"验证的就是用户用的"。
"""

from __future__ import annotations

import importlib.util
import math
from collections.abc import Callable
from typing import TYPE_CHECKING

from app.verification.common import SpectrumResult
from app.verification.reference import ReferenceUnavailable

if TYPE_CHECKING:
    import numpy as np
    from numpy.typing import NDArray

    from app.verification.cases.model import BenchmarkCase

# 材料复折射率解析器：material_name, 波长(nm) -> 复折射率
NkResolver = Callable[[str, float], complex]


def available() -> bool:
    """tmm 库是否可用。"""
    return importlib.util.find_spec("tmm") is not None


def coherent_tmm(
    polarization: str,
    n_list: list[complex],
    d_list: list[float],
    angle_deg: float,
    wavelength_nm: float,
) -> tuple[float, float]:
    """单点相干 TMM，返回 (R, T)。

    参数与 tmm.coh_tmm 对应；角度换算为弧度；d_list 首尾 inf 由调用方保证。
    """
    if not available():
        raise ReferenceUnavailable("tmm 库未安装（pip install tmm）")
    import tmm  # 延迟导入：仅在使用时加载

    theta0 = math.radians(angle_deg)
    try:
        result = tmm.coh_tmm(polarization, n_list, d_list, theta0, wavelength_nm)
    except (ValueError, AssertionError) as exc:
        raise ReferenceUnavailable(f"tmm 库计算失败：{exc}") from exc
    return float(result["R"]), float(result["T"])


def incoherent_tmm(
    polarization: str,
    n_list: list[complex],
    d_list: list[float],
    c_list: list[str],
    angle_deg: float,
    wavelength_nm: float,
) -> tuple[float, float]:
    """单点部分相干 TMM（inc_tmm），返回 (R, T)。

    c_list 与 n_list 等长：首尾固定 "i"（入射/出射半无限介质），中间层
    "c"/"i" 由相干性判定给出。角度换算为弧度。
    """
    if not available():
        raise ReferenceUnavailable("tmm 库未安装（pip install tmm）")
    import tmm  # 延迟导入：仅在使用时加载

    theta0 = math.radians(angle_deg)
    try:
        result = tmm.inc_tmm(polarization, n_list, d_list, c_list, theta0, wavelength_nm)
    except (ValueError, AssertionError) as exc:
        raise ReferenceUnavailable(f"tmm 库计算失败：{exc}") from exc
    return float(result["R"]), float(result["T"])


def _constant_n_lists(
    case: BenchmarkCase,
) -> tuple[list[complex], list[float]]:
    """常数层算例的 n_list（不随波长变化）与 d_list（tmm 约定）。"""
    cfg = case.config
    n_list: list[complex] = [complex(cfg.n0)]
    d_list: list[float] = [math.inf]
    for layer in case.layers:
        assert layer.n is not None
        n_list.append(complex(layer.n.real, layer.n.imag))
        d_list.append(layer.thickness_nm)
    n_list.append(complex(cfg.n_out))
    d_list.append(math.inf)
    return n_list, d_list


def _resolve_n_list_at_wl(
    case: BenchmarkCase,
    wavelength_nm: float,
    resolve: NkResolver,
) -> list[complex]:
    """逐波长解析 n_list（含材料层插值）。"""
    cfg = case.config
    n_list: list[complex] = [complex(cfg.n0)]
    for layer in case.layers:
        if layer.n is not None:
            n_list.append(complex(layer.n.real, layer.n.imag))
        else:
            assert layer.material_name is not None
            n_list.append(resolve(layer.material_name, wavelength_nm))
    n_list.append(complex(cfg.n_out))
    return n_list


def spectrum(
    case: BenchmarkCase,
    grid: NDArray[np.float64],
    resolve: NkResolver | None = None,
) -> SpectrumResult:
    """对算例在网格上逐波长计算 tmm 库光谱。

    resolve：材料名 → 复折射率 的解析器；算例含材料层时必传。
    """
    if not available():
        raise ReferenceUnavailable("tmm 库未安装（pip install tmm）")

    cfg = case.config
    has_material = any(layer.material_name is not None for layer in case.layers)
    if has_material and resolve is None:
        raise ValueError("算例含材料层，必须提供 resolve 解析器")

    if not has_material:
        n_list, d_list = _constant_n_lists(case)
    else:
        d_list = [math.inf, *[layer.thickness_nm for layer in case.layers], math.inf]

    r_vals: list[float] = []
    t_vals: list[float] = []
    for wl in grid:
        if has_material:
            assert resolve is not None  # 循环内类型收窄
            n_list_at_wl = _resolve_n_list_at_wl(case, float(wl), resolve)
        else:
            n_list_at_wl = n_list
        # 与线上管线同一相干性判定；存在非相干层时用 inc_tmm
        if has_material:
            from app.algorithms.optical_pipeline import decide_coherency

            thickness = [layer.thickness_nm for layer in case.layers]
            coherency = decide_coherency(
                n_list_at_wl[1:-1],
                thickness,
                float(wl),
                n0=cfg.n0,
                n_out=cfg.n_out,
                angle_deg=cfg.angle_deg,
            )
            if any(c == "i" for c in coherency):
                c_list = ["i", *coherency, "i"]
                r, t = incoherent_tmm(
                    cfg.polarization,
                    n_list_at_wl,
                    d_list,
                    c_list,
                    cfg.angle_deg,
                    float(wl),
                )
                r_vals.append(r)
                t_vals.append(t)
                continue
        r, t = coherent_tmm(
            cfg.polarization, n_list_at_wl, d_list, cfg.angle_deg, float(wl)
        )
        r_vals.append(r)
        t_vals.append(t)
    return SpectrumResult(
        wavelengths_nm=tuple(float(x) for x in grid),
        transmittance=tuple(t_vals),
        reflectance=tuple(r_vals),
        absorptance=tuple(1.0 - r - t for r, t in zip(r_vals, t_vals, strict=True)),
    )
