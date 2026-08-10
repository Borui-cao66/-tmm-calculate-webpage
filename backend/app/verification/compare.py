"""V4 对比统计模块（test.md §4，工程精度验收标准）。

纯函数，无 I/O：
- relative_error：相对误差（分母下限 DIV_EPSILON 避免除零）
- compare：逐点比对 T/R/A 与能量守恒，输出 ComparisonSummary
- 判定规则：达标占比 ≥ 95% 且最大值 < 5e-3，能量最大偏差 < 0.5%
- band_stats：标量指标（长波 ε / PAR / 热性能）相对误差比对

注意：V4 只依赖 ComparisonInput（V1 契约），不依赖 V2/V3 具体实现，
任何基准来源产出相同结构即可被比对。
"""

from __future__ import annotations

from app.verification.common import (
    DIV_EPSILON,
    ENERGY_DEV_THRESHOLD,
    PASS_RATIO_MIN,
    REL_ERR_MAX,
    REL_ERR_THRESHOLD,
    ComparisonInput,
    ComparisonSummary,
)


def relative_error(web: float, ref: float) -> float:
    """相对误差：|web − ref| / max(|ref|, DIV_EPSILON)。"""
    return abs(web - ref) / max(abs(ref), DIV_EPSILON)


def _point_stats(
    web: tuple[float, ...],
    ref: tuple[float, ...],
) -> tuple[float, float]:
    """逐点相对误差：返回 (达标占比, 最大误差)。"""
    count = len(web)
    if count == 0:
        return 1.0, 0.0
    pass_count = 0
    max_err = 0.0
    for w, r in zip(web, ref, strict=True):
        err = relative_error(w, r)
        max_err = max(max_err, err)
        if err < REL_ERR_THRESHOLD:
            pass_count += 1
    return pass_count / count, max_err


def _check_grid_alignment(comp: ComparisonInput) -> None:
    """校验两光谱波长网格一致（容差 1e-6 nm）。"""
    if len(comp.web.wavelengths_nm) != len(comp.reference.wavelengths_nm):
        raise ValueError("网页与基准光谱波长点数不一致")
    for ww, wr in zip(
        comp.web.wavelengths_nm,
        comp.reference.wavelengths_nm,
        strict=True,
    ):
        if abs(ww - wr) > 1e-6:
            raise ValueError(f"波长网格不一致：{ww} vs {wr}")


def compare(comp: ComparisonInput) -> ComparisonSummary:
    """逐点比对网页与基准光谱，输出判定结果。"""
    _check_grid_alignment(comp)
    if len(comp.web.transmittance) != len(comp.web.reflectance) or len(
        comp.web.transmittance
    ) != len(comp.web.absorptance):
        raise ValueError("网页光谱 R/T/A 数组长度不一致")

    t_ratio, t_max = _point_stats(
        comp.web.transmittance, comp.reference.transmittance
    )
    r_ratio, r_max = _point_stats(
        comp.web.reflectance, comp.reference.reflectance
    )
    a_ratio, a_max = _point_stats(
        comp.web.absorptance, comp.reference.absorptance
    )

    energy_max = 0.0
    for w, r, a in zip(
        comp.web.transmittance,
        comp.web.reflectance,
        comp.web.absorptance,
        strict=True,
    ):
        energy_max = max(energy_max, abs(r + w + a - 1.0))

    failures: list[str] = []
    for i, wl in enumerate(comp.web.wavelengths_nm):
        t_err = relative_error(
            comp.web.transmittance[i], comp.reference.transmittance[i]
        )
        r_err = relative_error(
            comp.web.reflectance[i], comp.reference.reflectance[i]
        )
        a_err = relative_error(
            comp.web.absorptance[i], comp.reference.absorptance[i]
        )
        if max(t_err, r_err, a_err) >= REL_ERR_THRESHOLD:
            failures.append(
                f"λ={wl:.1f}nm：T 误差 {t_err:.2e}，R 误差 {r_err:.2e}，"
                f"A 误差 {a_err:.2e}"
            )
            if len(failures) >= 10:
                break

    pass_ = (
        t_ratio >= PASS_RATIO_MIN
        and t_max < REL_ERR_MAX
        and r_ratio >= PASS_RATIO_MIN
        and r_max < REL_ERR_MAX
        and a_ratio >= PASS_RATIO_MIN
        and a_max < REL_ERR_MAX
        and energy_max < ENERGY_DEV_THRESHOLD
    )
    if energy_max >= ENERGY_DEV_THRESHOLD:
        failures.append(f"能量守恒偏差超限：|R+T+A−1|max={energy_max:.2e}")

    return ComparisonSummary(
        reference_name=comp.reference_name,
        t_pass_ratio=t_ratio,
        t_max_err=t_max,
        r_pass_ratio=r_ratio,
        r_max_err=r_max,
        a_pass_ratio=a_ratio,
        a_max_err=a_max,
        energy_max_dev=energy_max,
        pass_=pass_,
        failures=tuple(failures),
    )


def compare_scalar(
    web_value: float,
    ref_value: float,
    label: str,
    tolerance: float = REL_ERR_THRESHOLD,
) -> tuple[bool, float]:
    """标量指标（长波 ε / PAR / 热性能）相对误差比对。

    返回 (是否达标, 相对误差)。
    """
    err = relative_error(web_value, ref_value)
    return err < tolerance, err
