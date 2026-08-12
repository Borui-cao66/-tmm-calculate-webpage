"""光学计算管线核心（基于内嵌 tmm 参考库，替换原三级降级链）。

以 app.algorithms.tmm_reference（tmm v0.2.0 vendored）的 coh_tmm / inc_tmm
为唯一光学内核：

- 按相干性判定每层：单程透过率阈值 P = exp(-4π·d·Im(n·cosθ)/λ)，P < 阈值
  （默认 0.01）判为非相干；物理厚度 d/λ > COHERENT_MAX_THICKNESS_RATIO
  （厚膜去相干，避免厚透明层出现非物理干涉条纹）同样判为非相干；
- 全部相干时 inc_tmm 退化为单堆栈 coh_tmm（算法名 "tmm"）；
- 存在非相干层时走 inc_tmm 部分相干计算（算法名 "incoherent"）；
- 保留稳定性自检（有限/非负/能量守恒）：失败且存在非相干层时，全层按
  非相干重算一次；仍失败则抛出 ValueError（由编排层转为 AppError）。

算法名约定与前端展示/验证报告降级判定（algo != "tmm"）保持兼容。
"""

from __future__ import annotations

import numpy as np

from app.algorithms.tmm import stability_check, validate_rt_inputs
from app.algorithms.tmm_reference import inc_tmm, list_snell

# 单程透过率阈值：P < 该值判为非相干层（'i'）
COHERENCY_THRESHOLD = 0.01

# 物理厚度 / 波长上限：d/λ 超过该值判为非相干层（厚膜去相干）。
# 理由：膜厚远大于波长时，实际膜厚不均匀（通常 ±1~2%）会使相位随机化，
# 干涉条纹被平均掉；厚透明层继续按相干计算会出现非物理的 Fabry-Perot 条纹。
COHERENT_MAX_THICKNESS_RATIO = 2.0

# 完全吸收判定阈值：非相干层单程透过率 P 低于该值时（对应 αd > ~69，
# double 下 e^-αd 已下溢为 0），层视为完全不透光。inc_tmm 会将 P 钳制为
# 1e-30 避免除零，导致此类层仍输出 1e-30 量级伪透射；物理上透射应为 0
# （与 rii 等参考计算器的 double 下溢行为一致），由 compute 归零修正。
_OPAQUE_P_LIMIT = 1e-30

_ALGO_TMM = "tmm"
_ALGO_INCOHERENT = "incoherent"


def _full_stack(
    n_list: list[complex], thickness_nm: list[float], n0: float, n_out: float
) -> tuple[list[complex], list[float]]:
    """构造参考库需要的完整堆栈（入射介质 + 各层 + 出射介质）。"""
    return (
        [complex(n0), *[complex(n) for n in n_list], complex(n_out)],
        [np.inf, *[float(d) for d in thickness_nm], np.inf],
    )


def _single_pass_transmittance(
    n: complex, thickness_nm: float, wavelength_nm: float, cos_theta: complex
) -> float:
    """层内单程透过率 P = exp(-4π·d·Im(n·cosθ)/λ)（与 inc_tmm 的 P_list 同式）。"""
    return float(np.exp(-4.0 * np.pi * thickness_nm * (n * cos_theta).imag / wavelength_nm))


def decide_coherency(
    n_list: list[complex],
    thickness_nm: list[float],
    wavelength_nm: float,
    n0: float = 1.0,
    n_out: float = 1.5,
    angle_deg: float = 0.0,
) -> list[str]:
    """判定各层相干性，返回 'c'/'i' 列表（与 n_list 同序）。

    判为非相干（'i'）的条件（任一满足）：
    - 单程透过率低于阈值：P = exp(-4π·d·Im(n·cosθ)/λ) < COHERENCY_THRESHOLD；
    - 物理厚度远超波长：d/λ > COHERENT_MAX_THICKNESS_RATIO。

    角度与衰减因子均按参考库约定（scimath 复数角），保证判定与 inc_tmm
    内部计算一致。
    """
    full_n, _ = _full_stack(n_list, thickness_nm, n0, n_out)
    th_0 = np.radians(angle_deg)
    th_list = list_snell(np.asarray(full_n, dtype=complex), th_0)  # type: ignore[no-untyped-call]
    coherency: list[str] = []
    for i, n in enumerate(full_n[1:-1]):
        d = thickness_nm[i]
        if d / wavelength_nm > COHERENT_MAX_THICKNESS_RATIO:
            coherency.append("i")
            continue
        p = _single_pass_transmittance(n, thickness_nm[i], wavelength_nm, np.cos(th_list[i + 1]))
        coherency.append("i" if p < COHERENCY_THRESHOLD else "c")
    return coherency


def _run_inc_tmm(
    full_n: list[complex],
    full_d: list[float],
    coherency: list[str],
    wavelength_nm: float,
    n0: float,
    angle_deg: float,
    polarization: str,
) -> tuple[float, float, float]:
    """单次 inc_tmm 计算，返回 (R, T, A)。"""
    c_list = ["i", *coherency, "i"]
    th_0 = np.radians(angle_deg)
    data = inc_tmm(polarization, full_n, full_d, c_list, th_0, wavelength_nm)  # type: ignore[no-untyped-call]
    r_value = float(data["R"])
    t_value = float(data["T"])
    return r_value, t_value, 1.0 - r_value - t_value


def _has_fully_opaque_layer(
    n_list: list[complex],
    thickness_nm: list[float],
    wavelength_nm: float,
    coherency: list[str],
    n0: float,
    n_out: float,
    angle_deg: float,
) -> bool:
    """是否存在单程透过率低于 double 可表达下限的非相干层。

    此类层在 inc_tmm 内 P 被钳制为 _OPAQUE_P_LIMIT，最终透射会得到 1e-30
    量级伪值；物理上透射已下溢为 0，需由调用方归零。
    """
    full_n, _ = _full_stack(n_list, thickness_nm, n0, n_out)
    th_list = list_snell(np.asarray(full_n, dtype=complex), np.radians(angle_deg))  # type: ignore[no-untyped-call]
    return any(
        coherency[i] == "i"
        and _single_pass_transmittance(
            n_list[i], thickness_nm[i], wavelength_nm, np.cos(th_list[i + 1])
        )
        < _OPAQUE_P_LIMIT
        for i in range(len(coherency))
    )


def _apply_opaque_zero(t_value: float, r_value: float, opaque: bool) -> tuple[float, float]:
    """完全吸收层存在时，透射强制为 0（吸收 = 1 - R）。"""
    if not opaque:
        return t_value, 1.0 - r_value - t_value
    return 0.0, 1.0 - r_value


def compute(
    n_list: list[complex],
    thickness_nm: list[float],
    wavelength_nm: float,
    *,
    n0: float = 1.0,
    n_out: float = 1.5,
    angle_deg: float = 0.0,
    polarization: str = "s",
    energy_tol: float = 0.005,
) -> tuple[float, float, float, str, tuple[int, ...]]:
    """按相干性策略计算多层膜 R/T/A。

    返回 (R, T, A, 算法名, 非相干层索引元组)：
    - 算法名 "tmm"（全相干）或 "incoherent"（存在非相干层）；
    - 非相干层索引用于编排层记录降级事件（0 起，与 n_list 对应）。

    稳定性自检失败时：若存在非相干层，则全层按非相干重算一次；仍失败抛
    ValueError（由编排层转为业务错误）。
    """
    validate_rt_inputs(n_list, thickness_nm, wavelength_nm, angle_deg, polarization)
    full_n, full_d = _full_stack(n_list, thickness_nm, n0, n_out)
    coherency = decide_coherency(
        n_list, thickness_nm, wavelength_nm, n0=n0, n_out=n_out, angle_deg=angle_deg
    )
    inc_indices = tuple(i for i, c in enumerate(coherency) if c == "i")
    opaque = _has_fully_opaque_layer(
        n_list, thickness_nm, wavelength_nm, coherency, n0, n_out, angle_deg
    )

    r_value, t_value, a_value = _run_inc_tmm(
        full_n, full_d, coherency, wavelength_nm, n0, angle_deg, polarization
    )
    t_value, a_value = _apply_opaque_zero(t_value, r_value, opaque)
    ok, reason = stability_check(r_value, t_value, a_value, tol=energy_tol)
    if not ok and inc_indices:
        # 保守兜底：全部层按非相干重算一次
        r_value, t_value, a_value = _run_inc_tmm(
            full_n, full_d, ["i"] * len(coherency), wavelength_nm, n0, angle_deg, polarization
        )
        t_value, a_value = _apply_opaque_zero(t_value, r_value, opaque)
        ok, reason = stability_check(r_value, t_value, a_value, tol=energy_tol)
    if not ok:
        raise ValueError(f"光学计算不稳定（inc_tmm）：{reason}")

    algo = _ALGO_INCOHERENT if inc_indices else _ALGO_TMM
    return r_value, t_value, a_value, algo, inc_indices
